from hr_assistant.application.ports.chunk_index import SearchMode
from hr_assistant.application.use_cases.run_retrieval_eval import RunRetrievalEval
from hr_assistant.application.use_cases.validate_golden_dataset import ValidateGoldenDataset
from hr_assistant.domain.access import AccessLevel, Role
from hr_assistant.domain.evaluation import Category, EvalCase, Evidence
from tests.unit.application.fakes import FakeUow, FixedClock
from tests.unit.application.world import World, ingest, make_world, restricted


async def indexed_world() -> World:
    world = make_world()
    for key, level, text in (
        ("handbook", AccessLevel.ALL_EMPLOYEES, "Employees receive twenty six days of leave."),
        ("manager-guide", AccessLevel.MANAGERS, "Managers review performance twice a year."),
    ):
        version_id = await ingest(
            world, f"# {key}\n\n{text}".encode(), key=key, metadata=restricted(level)
        )
        await world.index_version.execute(version_id)
    return world


def runner(world: World) -> RunRetrievalEval:
    return RunRetrievalEval(search=world.search.search_with_diagnostics, clock=FixedClock())


CASES = [
    EvalCase(
        "a1",
        "twenty six days leave",
        Category.FACTUAL,
        Role.EMPLOYEE,
        "Sales",
        (Evidence("handbook", "twenty six days"),),
    ),
    EvalCase(
        "a2",
        "performance review",
        Category.RESTRICTED,
        Role.EMPLOYEE,
        "Sales",
        forbidden_documents=("manager-guide",),
    ),
    EvalCase("a3", "gym membership", Category.UNANSWERABLE, Role.EMPLOYEE, "Sales"),
]


async def test_every_case_is_run_with_its_own_principal_and_scored() -> None:
    world = await indexed_world()

    report = await runner(world).execute(
        CASES, label="t", mode=SearchMode.HYBRID, dataset="v0.jsonl", dataset_text="x"
    )

    assert [r.case_id for r in report.results] == ["a1", "a2", "a3"]
    assert report.results[0].evidence_ranks == (1,)
    assert report.results[1].acl_violations == 0  # the employee never receives the manager guide
    assert report.summary.metrics["hit@5"] == 1.0
    assert report.mode == "hybrid"
    assert report.dataset_fingerprint
    assert report.created_at.startswith("2026-11-17")
    assert all(r.latency_ms >= 0 for r in report.results)


async def test_a_broken_index_filter_shows_up_as_access_violations() -> None:
    world = await indexed_world()
    world.index.leak_everything = True

    report = await runner(world).execute(
        CASES, label="t", mode=SearchMode.HYBRID, dataset="v0.jsonl", dataset_text="x"
    )

    assert report.summary.metrics["acl_violations"] >= 1


async def test_validation_reads_the_stored_chunks() -> None:
    world = await indexed_world()
    validate = ValidateGoldenDataset(uow_factory=lambda: FakeUow(world.store))
    good = CASES[0]
    wrong = EvalCase(
        "bad",
        "q",
        Category.FACTUAL,
        Role.EMPLOYEE,
        "Sales",
        (Evidence("handbook", "thirty days"), Evidence("ghost", "x")),
    )

    problems = await validate.execute([good, wrong])

    assert len(problems) == 2
    assert "evidence not found" in problems[0]
    assert "does not exist" in problems[1]

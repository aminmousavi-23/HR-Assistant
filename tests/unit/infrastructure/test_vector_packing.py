from hr_assistant.infrastructure.postgres.embedding_cache import pack_vector, unpack_vector


def test_vectors_survive_packing_with_float32_precision() -> None:
    vector = [0.1, -0.25, 3.5, 0.0]

    restored = unpack_vector(pack_vector(vector))

    assert len(restored) == 4
    assert all(abs(a - b) < 1e-6 for a, b in zip(vector, restored, strict=True))


def test_a_768_dimensional_vector_takes_about_3_kilobytes() -> None:
    assert len(pack_vector([0.5] * 768)) == 768 * 4

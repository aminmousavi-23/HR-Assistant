import codecs


def decode_text(content: bytes) -> str:
    """Decode a text file: UTF-8 (with or without BOM), UTF-16 with BOM, then Windows-1256, the
    legacy Persian/Arabic Windows code page that older documents are often saved in."""
    if content.startswith(codecs.BOM_UTF8):
        return content.decode("utf-8-sig")
    if content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return content.decode("utf-16")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("cp1256", errors="replace")

# Dependency licenses

Read on 2026-12-04 from the installed package metadata of every package pinned in `requirements.lock` (40 of 40), with no
download. Read with `importlib.metadata` (License-Expression, then the license classifiers, then the License field); re-check after any change to the lock file.

**Result:** every license is permissive (MIT, BSD, Apache-2.0, PSF) except two under MPL 2.0, `certifi` and `pathspec`.
MPL 2.0 is file-level: those packages can be used unchanged by an MIT or Apache-2.0 project; only changes to their own files
would have to be shared under MPL. `pathspec` is a development tool only. Not covered: the optional `embeddings` extra
(`sentence-transformers` and its model files), which is not in the lock file and was not installed.

| Package | Version | License | Used for |
| --- | --- | --- | --- |
| annotated-doc | 0.0.5 | MIT | the app |
| annotated-types | 0.7.0 | MIT License | the app |
| anthropic | 0.125.0 | MIT License | model reader (optional `llm` extra) |
| anyio | 4.12.1 | MIT | the app |
| certifi | 2026.10.23 | Mozilla Public License 2.0 (MPL 2.0) | the app |
| click | 8.1.8 | BSD License | the app |
| coverage | 7.10.7 | Apache-2.0 | development and tests |
| distro | 1.9.0 | Apache Software License | model reader (optional `llm` extra) |
| docstring_parser | 0.18.0 | MIT License | model reader (optional `llm` extra) |
| exceptiongroup | 1.3.2 | MIT License | development and tests |
| fastapi | 0.128.8 | MIT | the app |
| h11 | 0.16.0 | MIT License | the app |
| httpcore | 1.0.9 | BSD-3-Clause | the app |
| httpx | 0.28.1 | BSD License | the app |
| idna | 3.20 | BSD-3-Clause | the app |
| iniconfig | 2.1.0 | MIT | development and tests |
| jiter | 0.16.0 | MIT | model reader (optional `llm` extra) |
| librt | 0.16.0 | MIT | development and tests |
| lxml | 6.1.3 | BSD-3-Clause | the app |
| mypy | 1.19.1 | MIT License | development and tests |
| mypy_extensions | 1.1.0 | MIT | development and tests |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | the app |
| pathspec | 1.1.1 | Mozilla Public License 2.0 (MPL 2.0) | development and tests |
| pluggy | 1.6.0 | MIT License | development and tests |
| pydantic | 2.13.5 | MIT | the app |
| pydantic_core | 2.46.5 | MIT | the app |
| Pygments | 2.21.0 | BSD-2-Clause | development and tests |
| pypdf | 6.21.4 | BSD-3-Clause | the app |
| pytest | 8.4.2 | MIT License | development and tests |
| pytest-cov | 7.1.0 | MIT | development and tests |
| python-docx | 1.2.0 | MIT License | the app |
| python-multipart | 0.0.20 | Apache-2.0 | the app |
| PyYAML | 6.0.3 | MIT License | the app |
| ruff | 0.17.6 | MIT | development and tests |
| sniffio | 1.3.1 | MIT License, Apache Software License | model reader (optional `llm` extra) |
| starlette | 0.49.3 | BSD-3-Clause | the app |
| tomli | 2.5.0 | MIT | development and tests |
| typing-inspection | 0.4.2 | MIT | the app |
| typing_extensions | 4.16.0 | PSF-2.0 | the app |
| uvicorn | 0.39.0 | BSD-3-Clause | the app |

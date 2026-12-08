# How a ranking is made

1. **Read.** `ingest.py` turns a PDF, Word or text file into text. `parse.py` or `extract.py` turns the text into a `Profile` of typed facts,
   with the line behind each skill.
2. **Compare text.** `embed.py` turns each resume's header, summary and experience into weighted words (TF-IDF), and compares them with
   the job. Names, emails and web addresses are left out. A small local language model can replace this with `JETTY_MATCH_EMBEDDER=minilm`.
3. **Score.** `engine.py` scores everyone in the pool. Nobody is filtered out first, so there is no search index to keep in step.
4. **Explain.** The same facts give the reasons, the points and the questions to ask.
5. **Keep.** `store.py` saves scores, points and people's decisions in one SQLite file, with an audit log.

Scoring everyone works because it is cheap: 10,000 short made-up resumes ranked in about 1 second the first time and 0.2 seconds after that
(2026-12-04, one laptop). They take about 30 seconds to read at each start. A search index is worth adding only if a real pool is too slow.

import os
import tempfile

# Keep test data out of the working folder.
os.environ.setdefault("JETTY_MATCH_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ["JETTY_MATCH_PARSER"] = "rules"

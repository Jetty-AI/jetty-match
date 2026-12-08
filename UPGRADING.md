# Upgrading

1. Stop JJ Match.
2. Back up with the version you have now: `jetty-match backup before-upgrade.db --actor "Your Name"`
3. Install the new version.
4. Start JJ Match. It upgrades the database the first time it opens it.

- Upgrades only add to the database. No record is removed or changed.
- If an upgrade stops partway, the database is left exactly as it was.
- To go back, stop JJ Match, reinstall the old version and use the backup file as `jetty_match.db`. Anything recorded after the
  upgrade is only in the newer file, so keep both.

**Tested:** every past database layout, made by the code of that time, opens with its records unchanged (`tests/test_migrations.py`).

**Adding a change (developers):** add a step to `MIGRATIONS` in `jetty_match/store.py`. Never edit a committed step. Then save
a database in the new layout, with made-up records, in `tests/old_databases/`.

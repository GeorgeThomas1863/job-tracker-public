"""How much work runs at once. The database pool is sized from these."""

# Boards listed and saved at once in a scrape run.
MAX_BOARDS_AT_ONCE = 20
# Job pages read in one run for one company whose listing names no titles, and how many at once.
MAX_TITLE_READS_PER_BOARD = 1000
MAX_TITLE_READS_AT_ONCE = 3
# Jobs graded at once within one user's matching task.
MAX_JOBS_AT_ONCE = 5
# Queue tasks the worker runs at once.
MAX_TASKS_AT_ONCE = 5

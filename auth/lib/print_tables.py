"""
Prints the SQL that creates the library's tables, for `psql`. Run it with
`python -m mre_auth.print_tables`.
"""

from importlib.resources import files


for sql_file in sorted(files("mre_auth.tables").iterdir(), key=lambda file: file.name):
    print(sql_file.read_text())

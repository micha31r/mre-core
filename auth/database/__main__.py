"""
Prints the SQL that creates the library's tables, for `psql`.
"""

from importlib.resources import files


sql_files = [file for file in files("mre_auth.tables").iterdir() if file.name.endswith(".sql")]

for sql_file in sorted(sql_files, key=lambda file: file.name):
    print(sql_file.read_text())

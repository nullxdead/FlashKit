# Contributing

Run the README checks with the system Python interpreter. Keep disk policy in core.py, operations in jobs.py and GTK code in main.py. Keep GTK mutations on the main loop. Add a file-backed regression test for changes to the writer. Never use a real device in CI.

Edit RELEASE.json, then run python3 release.py to regenerate package metadata. Edit snap/template.in and data/meta.xml.in instead of their generated copies. Add gettext entries in po/*.po for static UI strings, stage names and error codes. Copy po/en.po for a new language, translate msgstr, register the language in main.py and test msgfmt -c. Submit screenshots for visual changes.

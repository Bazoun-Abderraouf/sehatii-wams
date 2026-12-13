"""Shared helpers for the Sehatii WAMS services (not a service itself).

Every service puts the repository's ``libs/`` folder on ``sys.path`` in its
``manage.py`` and ``wsgi.py``, so ``import sehatii_common`` works without
packaging.
"""

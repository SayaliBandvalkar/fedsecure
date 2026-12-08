from whitenoise.storage import CompressedManifestStaticFilesStorage


class ForgivingManifestStaticFilesStorage(CompressedManifestStaticFilesStorage):
    """
    Like WhiteNoise's normal storage, but if a static file was added after the
    last `collectstatic`, it is served under its plain name instead of
    crashing the page with "Missing staticfiles manifest entry".
    (Run `python manage.py collectstatic` after updating to get the cached versions.)
    """
    manifest_strict = False

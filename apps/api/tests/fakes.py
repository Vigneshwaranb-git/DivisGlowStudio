class FakeStorage:
    """In-memory stand-in for S3/R2."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.presigned: list[tuple[str, str, int]] = []

    def presign_post(self, key, content_type, max_bytes, expires=600):
        self.presigned.append((key, content_type, max_bytes))
        return {
            "url": "https://storage.test/bucket",
            "fields": {"key": key, "Content-Type": content_type},
        }

    async def get(self, key):
        return self.objects[key]

    async def put(self, key, data, content_type):
        self.objects[key] = data

    async def delete(self, key):
        self.objects.pop(key, None)

    async def size(self, key):
        return len(self.objects[key]) if key in self.objects else None

    def public_url(self, key):
        return f"https://cdn.test/{key}"

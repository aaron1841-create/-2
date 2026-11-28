"""A string-keyed hash table using Horner hashing and separate chaining."""


class HashTable:
    INITIAL_CAPACITY = 8
    MAX_LOAD_FACTOR = 0.75

    def __init__(self):
        self._buckets = [[] for _ in range(self.INITIAL_CAPACITY)]
        self._size = 0

    @property
    def capacity(self):
        return len(self._buckets)

    @property
    def size(self):
        return self._size

    @property
    def load_factor(self):
        return self._size / self.capacity

    @staticmethod
    def _validate_key(key):
        if not isinstance(key, str):
            raise TypeError("키는 문자열이어야 합니다")

    @staticmethod
    def _bucket_index_for_capacity(key, capacity):
        value = 0
        for char in key:
            value = (31 * value + ord(char)) % capacity
        return value

    def bucket_index(self, key):
        self._validate_key(key)
        return self._bucket_index_for_capacity(key, self.capacity)

    def hash_trace(self, key):
        """Return the Horner hash value after processing each character."""
        self._validate_key(key)
        value = 0
        steps = []
        for char in key:
            value = (31 * value + ord(char)) % self.capacity
            steps.append(value)
        return steps

    def put(self, key, value):
        self._validate_key(key)
        index = self.bucket_index(key)
        bucket = self._buckets[index]

        for entry_index, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[entry_index] = (key, value)
                return

        bucket.append((key, value))
        self._size += 1
        if self.load_factor > self.MAX_LOAD_FACTOR:
            self._resize()

    def get(self, key):
        self._validate_key(key)
        bucket = self._buckets[self.bucket_index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        return None

    def items(self):
        for bucket in self._buckets:
            for entry in bucket:
                yield entry

    def _resize(self):
        old_buckets = self._buckets
        self._buckets = [[] for _ in range(len(old_buckets) * 2)]

        for bucket in old_buckets:
            for key, value in bucket:
                index = self._bucket_index_for_capacity(key, self.capacity)
                self._buckets[index].append((key, value))

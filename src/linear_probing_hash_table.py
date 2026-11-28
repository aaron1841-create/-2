"""A string-keyed hash table using Horner hashing and linear probing."""


class LinearProbingHashTable:
    INITIAL_CAPACITY = 8
    MAX_LOAD_FACTOR = 0.75

    def __init__(self):
        self._buckets = [None] * self.INITIAL_CAPACITY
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

    def _find_slot(self, key):
        start = self.bucket_index(key)
        for offset in range(self.capacity):
            index = (start + offset) % self.capacity
            entry = self._buckets[index]
            if entry is None or entry[0] == key:
                return index
        return None

    def put(self, key, value):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is None:
            self._resize()
            index = self._find_slot(key)
        if index is None:
            raise RuntimeError("확장 후에도 해시 테이블에 빈 슬롯이 없습니다")

        if self._buckets[index] is None:
            self._size += 1
        self._buckets[index] = (key, value)

        if self.load_factor > self.MAX_LOAD_FACTOR:
            self._resize()

    def get(self, key):
        self._validate_key(key)
        index = self._find_slot(key)
        if index is None:
            return None
        entry = self._buckets[index]
        if entry is None:
            return None
        return entry[1]

    def items(self):
        for entry in self._buckets:
            if entry is not None:
                yield entry

    def _resize(self):
        old_buckets = self._buckets
        self._buckets = [None] * (len(old_buckets) * 2)
        self._size = 0

        for entry in old_buckets:
            if entry is not None:
                index = self._find_slot(entry[0])
                if index is None:
                    raise RuntimeError("확장한 해시 테이블에 빈 슬롯이 없습니다")
                self._buckets[index] = entry
                self._size += 1

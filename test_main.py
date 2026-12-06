import unittest
import main


class KVStoreTests(unittest.TestCase):

    def setUp(self):
        main.database.clear()
        main.expirations.clear()
        main.hash_database.clear()
        main.list_database.clear()

    def test_set_and_get(self):
        main.set_value("name", "Michael", persist=False)
        self.assertEqual(main.get_value("name"), "Michael")

    def test_exists(self):
        main.set_value("age", "21", persist=False)
        self.assertEqual(main.exists("age"), 1)
        self.assertEqual(main.exists("missing"), 0)

    def test_delete(self):
        main.set_value("name", "Michael", persist=False)
        self.assertEqual(main.delete_value("name"), 1)
        self.assertIsNone(main.get_value("name"))

    def test_mset_and_mget(self):
        main.mset([("name", "Michael"), ("major", "IT")])
        self.assertEqual(
            main.mget(["name", "major"]),
            ["Michael", "IT"]
        )

    def test_range(self):
        main.set_value("banana", "yellow", persist=False)
        main.set_value("apple", "red", persist=False)
        main.set_value("cherry", "red", persist=False)
        self.assertEqual(
            main.range_keys("apple", "cherry"),
            ["apple", "banana", "cherry"]
        )

    def test_hash(self):
        main.hset("user", "name", "Michael")
        self.assertEqual(main.hget("user", "name"), "Michael")

    def test_list(self):
        main.rpush("colors", ["red", "blue"])
        main.lpush("colors", ["green"])
        self.assertEqual(
            main.lrange("colors", 0, 2),
            ["green", "red", "blue"]
        )

    def test_incr_and_decr(self):
        main.set_value("counter", "5", persist=False)
        self.assertEqual(main.incr("counter"), 6)
        self.assertEqual(main.decr("counter"), 5)

    def test_transaction_abort(self):
        main.set_value("balance", "100", persist=False)
        main.begin_transaction()
        main.incr("balance")
        main.abort_transaction()
        self.assertEqual(main.get_value("balance"), "100")

    def test_transaction_commit(self):
        main.begin_transaction()
        main.set_value("balance", "200")
        self.assertEqual(main.commit_transaction(), 1)
        self.assertEqual(main.get_value("balance"), "200")


if __name__ == "__main__":
    unittest.main()
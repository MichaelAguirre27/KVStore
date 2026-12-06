import time

database = []
expirations = []
hash_database = []
hash_snapshot = None
list_database = []
list_snapshot = None
DATA_FILE = "data.db"

transaction_active = False
transaction_snapshot = None
expiration_snapshot = None
pending_records = []

def write_record(record):
    """Save a record immediately or hold it during a transaction."""
    if transaction_active:
        pending_records.append(record)
    else:
        with open(DATA_FILE, "a") as file:
            file.write(record)


def save_to_disk(key, value):
    """Append a key-value pair to the database file."""
    write_record(f"{key}\t{value}\n")



def load_from_disk():
    """Restore database contents when the program starts."""
    try:
        with open(DATA_FILE, "r") as file:
            for line in file:
                line = line.rstrip("\n")

                if line == "__FLUSHDB__":
                    database.clear()
                    expirations.clear()
                    hash_database.clear()
                    list_database.clear()
                    continue

                if "\t" in line:
                    key, value = line.split("\t", 1)

                    if key == "__EXPIRE__":
                        expire_key_name, expiration_time = value.split("\t", 1)
                        expirations.append([expire_key_name, float(expiration_time)])

                    elif key == "__DEL__":
                        for item in database:
                            if item[0] == value:
                                database.remove(item)
                                break

                    elif key == "__HSET__":
                        parts = value.split("\t", 2)
                        if len(parts) == 3:
                            hash_key, field, hash_value = parts
                            hset(hash_key, field, hash_value, persist=False)

                    else:
                        set_value(key, value, persist=False)
                    
                elif key == "__LPUSH__":
                        parts = value.split("\t", 1)
                        if len(parts) == 2:
                          list_key, list_values = parts
                          lpush(list_key, list_values.split(), persist=False)
                elif key == "__RPUSH__":
                        parts = value.split("\t", 1)
                        if len(parts) == 2:
                         list_key, list_values = parts
                         rpush(list_key, list_values.split(), persist=False)
                    

    except FileNotFoundError:
        pass



def set_value(key, value, persist=True):
    """Store a value or overwrite an existing key."""
    clear_expiration(key)
    for item in database:
        if item[0] == key:
            item[1] = value

            if persist:
                save_to_disk(key, value)

            return

    database.append([key, value])

    if persist:
        save_to_disk(key, value)


def get_value(key):
    """Retrieve a value using its key."""
    for item in database:
        if item[0] == key:
            return item[1]

    return None

def delete_value(key):
    """Delete a key from the database."""
    for item in database:
        if item[0] == key:
            database.remove(item)
            write_record(f"__DEL__\t{key}\n")
            clear_expiration(key)
            return 1

    return 0


def exists(key):
    """Check whether a key exists."""
    for item in database:
        if item[0] == key:
            return 1

    return 0

def clear_expiration(key):
    """Remove an expiration setting for a key."""
    for item in expirations[:]:
        if item[0] == key:
            expirations.remove(item)


def expire_key(key, seconds):
    """Set an expiration time for a key."""
    if get_value(key) is None:
        return 0

    expiration_time = time.time() + seconds
    clear_expiration(key)
    expirations.append([key, expiration_time])

    write_record(f"__EXPIRE__\t{key}\t{expiration_time}\n")

    return 1


def get_ttl(key):
    """Return the remaining lifetime of a key."""
    if get_value(key) is None:
        return -2
    
    for item in expirations:
        if item[0] == key:
            remaining = int(item[1] - time.time())

            if remaining <= 0:
                delete_value(key)
                clear_expiration(key)
                return -2

            return remaining

    return -1

def begin_transaction():
    """Start a transaction and save the current database state."""
    global transaction_active, transaction_snapshot
    global expiration_snapshot, pending_records, hash_snapshot, list_snapshot

    if transaction_active:
        return 0

    transaction_snapshot = [item[:] for item in database]
    expiration_snapshot = [item[:] for item in expirations]
    hash_snapshot = [
    [item[0], [field[:] for field in item[1]]]
    for item in hash_database
]
    list_snapshot = [
    [item[0], item[1][:]]
    for item in list_database
]

    pending_records = []
    transaction_active = True

    return 1


def commit_transaction():
    """Save all transaction changes permanently."""
    global transaction_active, transaction_snapshot
    global expiration_snapshot, pending_records, hash_snapshot, list_snapshot

    if not transaction_active:
        return 0

    if pending_records:
        with open(DATA_FILE, "a") as file:
            file.writelines(pending_records)

    transaction_active = False
    transaction_snapshot = None
    expiration_snapshot = None
    hash_snapshot = None
    list_snapshot = None
    pending_records = []

    return 1


def abort_transaction():
    """Undo all changes made during a transaction."""
    global transaction_active, transaction_snapshot
    global expiration_snapshot, pending_records, hash_snapshot, list_snapshot

    if not transaction_active:
        return 0

    database.clear()
    database.extend([item[:] for item in transaction_snapshot])

    expirations.clear()
    expirations.extend([item[:] for item in expiration_snapshot])
    hash_database.clear()
    hash_database.extend([
    [item[0], [field[:] for field in item[1]]]
    for item in hash_snapshot
])
    list_database.clear()
    list_database.extend([
    [item[0], item[1][:]]
    for item in list_snapshot
])

    transaction_active = False
    transaction_snapshot = None
    expiration_snapshot = None
    pending_records = []
    hash_snapshot = None
    list_snapshot = None
    return 1

def hset(key, field, value, persist=True):
    """Store a field inside a hash."""
    for item in hash_database:
        if item[0] == key:
            for field_item in item[1]:
                if field_item[0] == field:
                    field_item[1] = value

                    if persist:
                        write_record(f"__HSET__\t{key}\t{field}\t{value}\n")

                    return 0

            item[1].append([field, value])

            if persist:
                write_record(f"__HSET__\t{key}\t{field}\t{value}\n")

            return 1

    hash_database.append([key, [[field, value]]])

    if persist:
        write_record(f"__HSET__\t{key}\t{field}\t{value}\n")

    return 1


def hget(key, field):
    """Retrieve a field from a hash."""
    for item in hash_database:
        if item[0] == key:
            for field_item in item[1]:
                if field_item[0] == field:
                    return field_item[1]

    return None


def hgetall(key):
    """Retrieve all fields and values in a hash."""
    for item in hash_database:
        if item[0] == key:
            return item[1]

    return []

def lpush(key, values, persist=True):
    """Insert values at the beginning of a list."""
    for item in list_database:
        if item[0] == key:
            for value in values:
                item[1].insert(0, value)

            if persist:
                write_record(f"__LPUSH__\t{key}\t{' '.join(values)}\n")

            return

    list_database.append([key, list(reversed(values))])

    if persist:
        write_record(f"__LPUSH__\t{key}\t{' '.join(values)}\n")


def rpush(key, values, persist=True):
    """Insert values at the end of a list."""
    for item in list_database:
        if item[0] == key:
            item[1].extend(values)

            if persist:
                write_record(f"__RPUSH__\t{key}\t{' '.join(values)}\n")

            return

    list_database.append([key, values[:]])

    if persist:
        write_record(f"__RPUSH__\t{key}\t{' '.join(values)}\n")

def lrange(key, start, end):
    """Retrieve elements from a list by index."""
    for item in list_database:
        if item[0] == key:
            return item[1][start:end + 1]

    return []

def incr(key):
    """Increase a numeric value by one."""
    value = get_value(key)

    if value is None:
        value = 0
    else:
        try:
            value = int(value)
        except ValueError:
            return "ERR"

    value += 1
    set_value(key, str(value))
    return value


def decr(key):
    """Decrease a numeric value by one."""
    value = get_value(key)

    if value is None:
        value = 0
    else:
        try:
            value = int(value)
        except ValueError:
            return "ERR"

    value -= 1
    set_value(key, str(value))
    return value

def flushdb():
    """Remove all data from the database."""
    database.clear()
    expirations.clear()
    hash_database.clear()
    list_database.clear()

    write_record("__FLUSHDB__\n")

    return "OK"

def range_keys(start, end):
    """Return keys within a lexicographical range."""
    result = []

    for item in database:
        key = item[0]

        if start <= key <= end:
            result.append(key)

    result.sort()
    return result


def mset(pairs):
    """Store multiple key-value pairs."""
    for key, value in pairs:
        set_value(key, value)


def mget(keys):
    """Retrieve multiple values."""
    results = []

    for key in keys:
        results.append(get_value(key))

    return results

def main():
    load_from_disk()

    print("KVStore database started!")

    while True:
        command = input("> ").strip().split()

        if not command:
            continue

        operation = command[0].upper()

        if operation == "SET" and len(command) >= 3:
            key = command[1]
            value = " ".join(command[2:])
            set_value(key, value)
            print("OK")

        elif operation == "GET" and len(command) == 2:
            value = get_value(command[1])
            print(value if value is not None else "(nil)")
        
        elif operation == "DEL" and len(command) == 2:
            result = delete_value(command[1])
            print(result)

        elif operation == "EXISTS" and len(command) == 2:
            print(exists(command[1]))

        elif operation == "MSET" and len(command) >= 3:
            arguments = command[1:]
        
        elif operation == "FLUSHDB" and len(command) == 1:
            print(flushdb())
            if len(arguments) % 2 != 0:
                print("Invalid number of arguments")
            else:
                pairs = []

                for i in range(0, len(arguments), 2):
                    pairs.append((arguments[i], arguments[i + 1]))

                mset(pairs)
                print("OK")

        elif operation == "MGET" and len(command) >= 2:
            results = mget(command[1:])

            for value in results:
                print(value if value is not None else "(nil)")
        

        elif operation == "EXPIRE" and len(command) == 3:
            try:
                seconds = int(command[2])

                if seconds <= 0:
                    print(0)
                else:
                    print(expire_key(command[1], seconds))

            except ValueError:
                print("Invalid expiration time")

        elif operation == "TTL" and len(command) == 2:
            print(get_ttl(command[1]))
        
        elif operation == "RANGE" and len(command) == 3:
            keys = range_keys(command[1], command[2])

            for key in keys:
                print(key)
        
        elif operation == "HSET" and len(command) >= 4:
            key = command[1]
            field = command[2]
            value = " ".join(command[3:])
            hset(key, field, value)
            print("OK")

        elif operation == "HGET" and len(command) == 3:
            value = hget(command[1], command[2])
            print(value if value is not None else "(nil)")

        elif operation == "HGETALL" and len(command) == 2:
            results = hgetall(command[1])

            if not results:
                print("(nil)")
            else:
                for field, value in results:
                    print(field)
                    print(value)

        elif operation == "LPUSH" and len(command) >= 3:
            key = command[1]
            values = command[2:]
            lpush(key, values)
            print("OK")

        elif operation == "RPUSH" and len(command) >= 3:
            key = command[1]
            values = command[2:]
            rpush(key, values)
            print("OK")

        elif operation == "LRANGE" and len(command) == 4:
            try:
                start = int(command[2])
                end = int(command[3])
                results = lrange(command[1], start, end)

                for value in results:
                    print(value)

            except ValueError:
                print("Invalid list index")
        
        elif operation == "INCR" and len(command) == 2:
            print(incr(command[1]))

        elif operation == "DECR" and len(command) == 2:
            print(decr(command[1]))

        elif operation == "BEGIN":
            print("OK" if begin_transaction() else "Transaction already active")

        elif operation == "COMMIT":
            print("OK" if commit_transaction() else "No active transaction")

        elif operation == "ABORT":
            print("OK" if abort_transaction() else "No active transaction")
        elif operation == "EXIT":
            print("Goodbye!")
            break

        else:
            print("Invalid command")


if __name__ == "__main__":
    main()

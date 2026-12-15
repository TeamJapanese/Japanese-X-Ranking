
import os
from pymongo import MongoClient, DESCENDING
from pymongo.errors import PyMongoError

# -------------------- DB SETUP -------------------- #

MONGO_URL = os.environ.get("MONGO_URL")

if not MONGO_URL:
    raise RuntimeError("MONGO_URL environment variable is not set")

mongo = MongoClient(MONGO_URL)
db = mongo["TeamJapanese"]

users_col = db["users"]
groups_col = db["groups"]
group_users_col = db["group_users"]


# -------------------- USERS -------------------- #

def add_user(user_id: int, name: str):
    users_col.update_one(
        {"user_id": int(user_id)},
        {
            "$set": {"name": name or "Unknown"},
            "$setOnInsert": {
                "user_id": int(user_id),
                "points": 0,
                "coins": 0
            }
        },
        upsert=True
    )


def update_user(user_id: int, points: int = 0, coins: int = 0):
    users_col.update_one(
        {"user_id": int(user_id)},
        {
            "$inc": {
                "points": int(points),
                "coins": int(coins)
            }
        },
        upsert=True
    )


def add_points(user_id: int, points: int = 0, coins: int = 0):
    update_user(user_id, points, coins)


def get_user(user_id: int):
    return users_col.find_one({"user_id": int(user_id)})


def get_top_users(limit: int = 10):
    return list(
        users_col.find(
            {"user_id": {"$exists": True}},
            {"_id": 0, "user_id": 1, "name": 1, "points": 1}
        )
        .sort([
            ("points", DESCENDING),
            ("user_id", 1)
        ])
        .limit(limit)
    )


def get_user_rank(user_id: int):
    user = get_user(user_id)

    if not user:
        return None, None

    points = int(user.get("points", 0) or 0)

    rank = users_col.count_documents({
        "user_id": {"$exists": True},
        "points": {"$gt": points}
    }) + 1

    return rank, user


# -------------------- GROUPS -------------------- #

def add_group(group_id: int, title: str):
    groups_col.update_one(
        {"group_id": int(group_id)},
        {
            "$set": {"title": title},
            "$setOnInsert": {"group_id": int(group_id)}
        },
        upsert=True
    )


def get_group(group_id: int):
    return groups_col.find_one({"group_id": int(group_id)})


def get_all_group_ids():
    return [
        group["group_id"]
        for group in groups_col.find(
            {"group_id": {"$exists": True}},
            {"_id": 0, "group_id": 1}
        )
    ]


# -------------------- GROUP USERS -------------------- #

def add_group_user(group_id: int, user_id: int, name: str):
    group_users_col.update_one(
        {
            "group_id": int(group_id),
            "user_id": int(user_id)
        },
        {
            "$set": {"name": name or "Unknown"},
            "$setOnInsert": {
                "group_id": int(group_id),
                "user_id": int(user_id),
                "points": 0,
                "coins": 0
            }
        },
        upsert=True
    )


def update_group_user(
    group_id: int,
    user_id: int,
    points: int = 0,
    coins: int = 0
):
    group_users_col.update_one(
        {
            "group_id": int(group_id),
            "user_id": int(user_id)
        },
        {
            "$inc": {
                "points": int(points),
                "coins": int(coins)
            }
        },
        upsert=True
    )


def get_group_top_users(group_id: int, limit: int = 10):
    return list(
        group_users_col.find(
            {
                "group_id": int(group_id),
                "user_id": {"$exists": True}
            },
            {"_id": 0, "user_id": 1, "name": 1, "points": 1}
        )
        .sort([
            ("points", DESCENDING),
            ("user_id", 1)
        ])
        .limit(limit)
    )


def get_group_user_rank(group_id: int, user_id: int):
    user = group_users_col.find_one({
        "group_id": int(group_id),
        "user_id": int(user_id)
    })

    if not user:
        return None, None

    points = int(user.get("points", 0) or 0)

    rank = group_users_col.count_documents({
        "group_id": int(group_id),
        "user_id": {"$exists": True},
        "points": {"$gt": points}
    }) + 1

    return rank, user


def get_group_users_count(group_id: int):
    return group_users_col.count_documents({
        "group_id": int(group_id),
        "user_id": {"$exists": True}
    })


# -------------------- GAME SCORE SYNC -------------------- #

def record_game_result(
    user_id: int,
    name: str,
    points: int = 0,
    coins: int = 0,
    group_id: int = None
):
    user_id = int(user_id)
    points = int(points)
    coins = int(coins)

    # Update global user
    add_user(user_id, name)
    update_user(user_id, points, coins)

    # Update group-specific user
    if group_id is not None and int(group_id) < 0:
        add_group_user(group_id, user_id, name)
        update_group_user(group_id, user_id, points, coins)

    return True


# -------------------- BROADCAST HELPERS -------------------- #

def _to_telegram_id(value, allow_negative=False):

    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        if value > 0 or (allow_negative and value < 0):
            return value
        return None

    if isinstance(value, str):
        value = value.strip()

        if value.isdigit():
            result = int(value)
            return result if result > 0 else None

        if allow_negative and value.startswith("-"):
            digits = value[1:]

            if digits.isdigit() and int(digits) > 0:
                return -int(digits)

    return None


def get_all_user_ids():
    user_ids = set()

    for user in users_col.find(
        {},
        {"_id": 1, "user_id": 1}
    ):
        user_id = _to_telegram_id(user.get("user_id"))

        if user_id is None:
            user_id = _to_telegram_id(user.get("_id"))

        if user_id is not None:
            user_ids.add(user_id)

    return list(user_ids)


def get_all_group_ids():
    group_ids = set()

    for group in groups_col.find(
        {},
        {"_id": 1, "group_id": 1}
    ):
        group_id = _to_telegram_id(
            group.get("group_id"),
            allow_negative=True
        )

        if group_id is None:
            group_id = _to_telegram_id(
                group.get("_id"),
                allow_negative=True
            )

        if group_id is not None:
            group_ids.add(group_id)

    return list(group_ids)


def get_all_users():
    return users_col.find({}, {"_id": 1, "user_id": 1})


def get_all_groups():
    return groups_col.find({}, {"_id": 1, "group_id": 1})


# -------------------- COUNTS -------------------- #

def total_users():
    return users_col.count_documents({
        "user_id": {"$exists": True}
    })


def total_groups():
    return groups_col.count_documents({
        "group_id": {"$exists": True}
    })


def get_users_count():
    return total_users()


def get_groups_count():
    return total_groups()


def get_total_group_players():
    return group_users_col.count_documents({
        "user_id": {"$exists": True}
    })


# -------------------- DATABASE HEALTH -------------------- #

def check_database():
    try:
        mongo.admin.command("ping")
        return True
    except PyMongoError:
        return False
        

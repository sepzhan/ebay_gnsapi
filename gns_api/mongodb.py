import pymongo
from mongomock.database import Database


def get_mongodb_handle(db_name: str, host: str, port: str, username: str, password: str, authsource: str) -> Database:
    client = pymongo.MongoClient(host=host, port=port, username=username, password=password, authSource=authsource)
    mongo_db: Database = client[db_name]
    return mongo_db

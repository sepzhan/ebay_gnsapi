import logging
import math
import time
from typing import Any, Awaitable, Literal, Union

import redis
from redis import WatchError

from gns_api.default_settings import api_settings as settings

logger = logging.getLogger(__name__)

TOKEN_REDIS_SETTINGS = settings.TOKEN_REDIS


class RedisHandler:
    conn = redis.StrictRedis(**TOKEN_REDIS_SETTINGS, decode_responses=True)

    @classmethod
    def set(cls, *args: Any, **kwargs: Any) -> bool | None:
        return cls.conn.set(*args, **kwargs)  # type:ignore

    @classmethod
    def get(cls, *args: Any, **kwargs: Any) -> str | None:
        return cls.conn.get(*args, **kwargs)  # type:ignore

    @classmethod
    def delete(cls, *args: Any) -> int:
        return cls.conn.delete(*args)  # type:ignore

    @classmethod
    def set_connection(cls, host: str, port: int, database: int = 0, decode_responses: Literal[True] = True) -> None:
        cls.conn = redis.StrictRedis(host=host, port=port, db=database, decode_responses=decode_responses)

    @classmethod
    def acquire_lock_with_timeout(cls, lock_name: str, lock_timeout: int = 4) -> str | bool:
        """
        distributed lock base on Redis

        :param conn: Redis connection
        :param lock_name: lock name
        :param lock_timeout: set timeout of lock，default 2 seconds
        :return:
        """

        # identifier = str(uuid.uuid4())
        identifier = str(time.time())
        lock_timeout = int(math.ceil(lock_timeout))

        if cls.conn.ttl(lock_name) == -1:
            cls.conn.delete(lock_name)

        if cls.conn.set(lock_name, identifier, ex=lock_timeout, nx=True):
            return identifier
        return False

    @classmethod
    def release_lock(cls, lock_name: str, identifier: str) -> bool:
        """
        release lock

        :param conn: Redis connection
        :param lock_name: lock name
        :param identifier: lock identifier
        :return:
        """
        # the transaction of redis in Python realize by pipeline
        with cls.conn.pipeline() as pipe:

            while True:
                try:
                    # put a WATCH on the key that holds our sequence value
                    pipe.watch(lock_name)  # type:ignore
                    # after WATCHing, the pipeline is put into immediate execution
                    # mode until we tell it to start buffering commands again.
                    # this allows us to get the current value of our sequence
                    iden = pipe.get(lock_name)
                    # check if the lock belong to me
                    if iden and iden == identifier:
                        # put the pipeline back into buffered mode with MULTI
                        pipe.multi()
                        pipe.delete(lock_name)
                        # and finally, execute the pipeline (the delete command)
                        pipe.execute()  # type:ignore
                        # if a WatchError wasn't raised during execution, everything
                        # we just did happened atomically.
                        return True
                    # lock belong to others: before release the lock, the lock in
                    # somehow be use by external app
                    pipe.unwatch()
                    break
                except WatchError:
                    # another client must have changed lock between
                    # the time we started WATCHing it and the pipeline's execution.
                    # our best bet is to just retry.
                    continue
            return False

    @classmethod
    def set_token_and_release_lock(cls, lock_name: str, identifier: str | bool, token_name: str, token: str) -> bool:
        """
        set token and then try to release lock

        :param conn: Redis connection
        :param lock_name: lock name
        :param identifier: lock identifier
        :param token:
        :param token_name:
        :return:
        """
        with cls.conn.pipeline() as pipe:

            while True:
                try:
                    pipe.watch(lock_name)  # type:ignore
                    pipe.set(token_name, token)
                    iden = pipe.get(lock_name)
                    if iden and iden == identifier:
                        # block action before execute
                        pipe.multi()
                        pipe.delete(lock_name)
                        pipe.execute()  # type:ignore
                        logger.debug("save new token in redis")
                        return True
                    #  timeout, break, to wait other procession update the token
                    pipe.unwatch()
                    break
                except WatchError:
                    continue
            return False

    @classmethod
    def get_token(cls, lock_name: str, token_name: str, timeout: int = 5) -> str | None:
        start_time = time.time()
        while time.time() - start_time < timeout:
            if not cls.conn.get(lock_name):  # if no lock
                logger.debug(f"redis no lock: {lock_name}, try to get token: {token_name}")
                return cls.conn.get(token_name)  # type:ignore  # retrieve token
            time.sleep(0.01)  # after 0.01s try to check if lock is release

        logger.error("get token timeout")

    @classmethod
    def get_or_set_single_lock_with_timeout(cls, lock_name: str, data: str, lock_timeout: int = 60 * 10) -> str | None:
        """
        get current single lock key value, if none then set one
        """

        lock_timeout = int(math.ceil(lock_timeout))

        if cls.conn.ttl(lock_name) == -1:
            cls.conn.delete(lock_name)

        if cls.conn.set(lock_name, data, ex=lock_timeout, nx=True):
            return None

        return cls.conn.get(lock_name)  # type:ignore

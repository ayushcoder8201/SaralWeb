"""
module.py - Persistent Priority Queue Implementation

This module provides a production-grade Persistent Priority Queue in Python backed by
PostgreSQL persistence and in-memory dual binary heap data structures.

Architecture Overview:
- PriorityQueueItem: Immutable data record representing a queue item.
- PriorityQueueRepository: Handles transactional CRUD operations on PostgreSQL.
- PersistentPriorityQueue: Exposes the primary Priority Queue API using dual binary heaps
  (min-heap and max-heap) with lazy deletion and deterministic sequence tie-breaking.
"""

from dataclasses import dataclass
from datetime import datetime
import heapq
import math
import os
from typing import Any, Dict, List, Optional, Tuple, Union

from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

# Load environment variables from .env file if present
load_dotenv()


# ==============================================================================
# EXCEPTIONS HIERARCHY
# ==============================================================================

class PersistentPriorityQueueError(Exception):
    """Base exception for all priority queue errors."""
    pass


class EmptyQueueError(PersistentPriorityQueueError):
    """Raised when performing pop or peek operations on an empty queue."""
    pass


class ItemNotFoundError(PersistentPriorityQueueError):
    """Raised when an operation targets a non-existent item ID."""
    pass


class InvalidPriorityError(PersistentPriorityQueueError):
    """Raised when an invalid priority value (NaN, Infinity, non-numeric) is provided."""
    pass


class DatabaseError(PersistentPriorityQueueError):
    """Raised when database connection or SQL transaction failures occur."""
    pass


# ==============================================================================
# DATA MODEL
# ==============================================================================

@dataclass
class PriorityQueueItem:
    """
    Represents an item stored within the Persistent Priority Queue.

    Attributes:
        id (int): Unique database primary key identifier.
        value (str): Payload string/value associated with the item.
        priority (float): Numerical priority (lower numeric value = higher min-priority).
        sequence_number (int): Auto-incrementing insertion order index used for tie-breaking.
        created_at (datetime): Timestamp when the item was inserted into PostgreSQL.
    """
    id: int
    value: str
    priority: float
    sequence_number: int
    created_at: datetime

    def to_dict(self) -> Dict[str, Any]:
        """Returns dictionary representation of the item."""
        return {
            "id": self.id,
            "value": self.value,
            "priority": self.priority,
            "sequence_number": self.sequence_number,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ==============================================================================
# DATABASE REPOSITORY LAYER
# ==============================================================================

class PriorityQueueRepository:
    """
    Encapsulates all direct PostgreSQL interactions for queue item persistence.
    Uses parameterized SQL queries to prevent SQL injection and ensures atomic transactions.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[Union[int, str]] = None,
        dbname: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.host = host or os.getenv("DB_HOST", "localhost")
        self.port = int(port or os.getenv("DB_PORT", 5432))
        self.dbname = dbname or os.getenv("DB_NAME", "priority_queue_db")
        self.user = user or os.getenv("DB_USER", "postgres")
        self.password = password or os.getenv("DB_PASSWORD", "")

    def get_connection(self) -> psycopg.Connection:
        """Establishes and returns a new PostgreSQL database connection."""
        try:
            conn = psycopg.connect(
                host=self.host,
                port=self.port,
                dbname=self.dbname,
                user=self.user,
                password=self.password,
                row_factory=dict_row,
            )
            return conn
        except psycopg.Error as e:
            raise DatabaseError(f"Failed to connect to PostgreSQL database: {e}") from e

    def init_schema(self) -> None:
        """Initializes database schema and required indexes if they do not exist."""
        sql = """
        CREATE TABLE IF NOT EXISTS priority_queue_items (
            id SERIAL PRIMARY KEY,
            value TEXT NOT NULL,
            priority DOUBLE PRECISION NOT NULL,
            sequence_number BIGSERIAL NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_priority_sequence 
        ON priority_queue_items (priority ASC, sequence_number ASC);

        CREATE INDEX IF NOT EXISTS idx_sequence_number 
        ON priority_queue_items (sequence_number ASC);
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
        except psycopg.Error as e:
            raise DatabaseError(f"Failed to initialize database schema: {e}") from e

    def fetch_all(self) -> List[PriorityQueueItem]:
        """Fetches all queue items ordered by sequence_number."""
        sql = """
        SELECT id, value, priority, sequence_number, created_at
        FROM priority_queue_items
        ORDER BY sequence_number ASC;
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    rows = cur.fetchall()
                    return [
                        PriorityQueueItem(
                            id=r["id"],
                            value=r["value"],
                            priority=float(r["priority"]),
                            sequence_number=r["sequence_number"],
                            created_at=r["created_at"],
                        )
                        for r in rows
                    ]
        except psycopg.Error as e:
            raise DatabaseError(f"Failed to fetch items from database: {e}") from e

    def insert(self, value: str, priority: float) -> PriorityQueueItem:
        """Persists a new item into PostgreSQL within an atomic transaction."""
        sql = """
        INSERT INTO priority_queue_items (value, priority)
        VALUES (%s, %s)
        RETURNING id, value, priority, sequence_number, created_at;
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (value, priority))
                    row = cur.fetchone()
                conn.commit()

            return PriorityQueueItem(
                id=row["id"],
                value=row["value"],
                priority=float(row["priority"]),
                sequence_number=row["sequence_number"],
                created_at=row["created_at"],
            )
        except psycopg.Error as e:
            raise DatabaseError(f"Database insertion failed: {e}") from e

    def update_priority(self, item_id: int, new_priority: float) -> PriorityQueueItem:
        """Updates the priority of an existing item in PostgreSQL."""
        sql = """
        UPDATE priority_queue_items
        SET priority = %s
        WHERE id = %s
        RETURNING id, value, priority, sequence_number, created_at;
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (new_priority, item_id))
                    row = cur.fetchone()
                conn.commit()

            if not row:
                raise ItemNotFoundError(f"Item with ID {item_id} does not exist in database.")

            return PriorityQueueItem(
                id=row["id"],
                value=row["value"],
                priority=float(row["priority"]),
                sequence_number=row["sequence_number"],
                created_at=row["created_at"],
            )
        except ItemNotFoundError:
            raise
        except psycopg.Error as e:
            raise DatabaseError(f"Database update failed for ID {item_id}: {e}") from e

    def delete(self, item_id: int) -> bool:
        """Deletes an item by ID from PostgreSQL."""
        sql = "DELETE FROM priority_queue_items WHERE id = %s RETURNING id;"
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (item_id,))
                    row = cur.fetchone()
                conn.commit()
            return bool(row)
        except psycopg.Error as e:
            raise DatabaseError(f"Database deletion failed for ID {item_id}: {e}") from e

    def clear(self) -> None:
        """Deletes all items from the database table."""
        sql = "TRUNCATE TABLE priority_queue_items RESTART IDENTITY;"
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
        except psycopg.Error as e:
            raise DatabaseError(f"Failed to clear database table: {e}") from e


# ==============================================================================
# MAIN PERSISTENT PRIORITY QUEUE CLASS
# ==============================================================================

class PersistentPriorityQueue:
    """
    A persistent priority queue implementation using dual binary heaps (min-heap and max-heap)
    in memory coupled with PostgreSQL relational persistence.

    Required Operations:
        - insert(value, priority) -> PriorityQueueItem
        - extract_min() -> PriorityQueueItem
        - extract_max() -> PriorityQueueItem
        - peek(min_heap=True) -> PriorityQueueItem
        - update(item_id, new_priority) -> PriorityQueueItem
        - delete(item_id) -> PriorityQueueItem
        - is_empty() -> bool
    """

    def __init__(
        self,
        repository: Optional[PriorityQueueRepository] = None,
        db_config: Optional[Dict[str, Any]] = None,
    ):
        """
        Initializes the queue and restores persistent state from PostgreSQL.
        """
        if repository is not None:
            self.repo = repository
        elif db_config is not None:
            self.repo = PriorityQueueRepository(**db_config)
        else:
            self.repo = PriorityQueueRepository()

        # Initialize schema if table does not exist
        self.repo.init_schema()

        # Primary state dictionary: item_id -> PriorityQueueItem
        self._items: Dict[int, PriorityQueueItem] = {}

        # Heaps store tuples:
        # Min Heap: (priority, sequence_number, item_id)
        # Max Heap: (-priority, sequence_number, item_id)
        self._min_heap: List[Tuple[float, int, int]] = []
        self._max_heap: List[Tuple[float, int, int]] = []

        # Load persisted items from DB into memory
        self._reload_from_db()

    def _reload_from_db(self) -> None:
        """Restores in-memory heaps and map from PostgreSQL persistent storage."""
        items = self.repo.fetch_all()
        self._items = {item.id: item for item in items}
        self._min_heap = [(item.priority, item.sequence_number, item.id) for item in items]
        self._max_heap = [(-item.priority, item.sequence_number, item.id) for item in items]
        heapq.heapify(self._min_heap)
        heapq.heapify(self._max_heap)

    def _validate_priority(self, priority: Any) -> float:
        """Validates and converts input priority to float."""
        if priority is None or isinstance(priority, bool):
            raise InvalidPriorityError(f"Invalid priority type: {type(priority).__name__}")
        try:
            val = float(priority)
        except (ValueError, TypeError) as e:
            raise InvalidPriorityError(f"Priority must be numeric. Received: {priority}") from e

        if math.isnan(val) or math.isinf(val):
            raise InvalidPriorityError(f"Priority cannot be NaN or Infinity. Received: {val}")

        return val

    def _clean_min_heap(self) -> None:
        """
        Lazy deletion handler for min-heap.
        Discards top heap entries that have been deleted or updated to a different priority.
        """
        while self._min_heap:
            p, seq, item_id = self._min_heap[0]
            item = self._items.get(item_id)
            if item is None or item.priority != p:
                heapq.heappop(self._min_heap)
            else:
                break

    def _clean_max_heap(self) -> None:
        """
        Lazy deletion handler for max-heap.
        Discards top heap entries that have been deleted or updated to a different priority.
        """
        while self._max_heap:
            neg_p, seq, item_id = self._max_heap[0]
            item = self._items.get(item_id)
            if item is None or item.priority != -neg_p:
                heapq.heappop(self._max_heap)
            else:
                break

    # --------------------------------------------------------------------------
    # PUBLIC API REQUIRED METHODS
    # --------------------------------------------------------------------------

    def insert(self, value: Any, priority: Union[int, float]) -> PriorityQueueItem:
        """
        Inserts a new item into the priority queue. Persists change to PostgreSQL.

        Args:
            value: Item content/payload (stringified if complex object).
            priority: Numerical priority (lower value = higher min-priority).

        Returns:
            PriorityQueueItem: Created item object with assigned database ID.
        """
        valid_priority = self._validate_priority(priority)
        val_str = str(value)

        # Transactional insert in PostgreSQL
        item = self.repo.insert(val_str, valid_priority)

        # Update in-memory state
        self._items[item.id] = item
        heapq.heappush(self._min_heap, (item.priority, item.sequence_number, item.id))
        heapq.heappush(self._max_heap, (-item.priority, item.sequence_number, item.id))

        return item

    def extract_min(self) -> PriorityQueueItem:
        """
        Removes and returns the item with the minimum priority (lowest numerical value).
        In case of duplicate priorities, items are extracted in FIFO sequence.

        Returns:
            PriorityQueueItem: Item extracted from queue.

        Raises:
            EmptyQueueError: If queue is empty.
        """
        self._clean_min_heap()
        if self.is_empty():
            raise EmptyQueueError("Cannot extract min from an empty priority queue.")

        _, _, item_id = heapq.heappop(self._min_heap)
        item = self._items[item_id]

        # Delete from PostgreSQL repository
        self.repo.delete(item_id)

        # Remove from state dictionary
        del self._items[item_id]

        return item

    def extract_max(self) -> PriorityQueueItem:
        """
        Removes and returns the item with the maximum priority (highest numerical value).
        In case of duplicate priorities, items are extracted in FIFO sequence.

        Returns:
            PriorityQueueItem: Item extracted from queue.

        Raises:
            EmptyQueueError: If queue is empty.
        """
        self._clean_max_heap()
        if self.is_empty():
            raise EmptyQueueError("Cannot extract max from an empty priority queue.")

        _, _, item_id = heapq.heappop(self._max_heap)
        item = self._items[item_id]

        # Delete from PostgreSQL repository
        self.repo.delete(item_id)

        # Remove from state dictionary
        del self._items[item_id]

        return item

    def peek(self, min_heap: bool = True) -> PriorityQueueItem:
        """
        Returns the top item without removing it from the queue.

        Args:
            min_heap (bool): If True (default), peeks minimum priority item.
                             If False, peeks maximum priority item.

        Returns:
            PriorityQueueItem: Top item in the queue.

        Raises:
            EmptyQueueError: If queue is empty.
        """
        if min_heap:
            self._clean_min_heap()
            if self.is_empty():
                raise EmptyQueueError("Cannot peek an empty priority queue.")
            item_id = self._min_heap[0][2]
            return self._items[item_id]
        else:
            self._clean_max_heap()
            if self.is_empty():
                raise EmptyQueueError("Cannot peek an empty priority queue.")
            item_id = self._max_heap[0][2]
            return self._items[item_id]

    def update(self, item_id: int, new_priority: Union[int, float]) -> PriorityQueueItem:
        """
        Updates the priority of an existing item in place. Persists change to PostgreSQL.

        Args:
            item_id: Unique database ID of the item.
            new_priority: New numerical priority value.

        Returns:
            PriorityQueueItem: Updated item record.

        Raises:
            ItemNotFoundError: If item_id does not exist.
            InvalidPriorityError: If new_priority is invalid.
        """
        valid_priority = self._validate_priority(new_priority)

        if item_id not in self._items:
            raise ItemNotFoundError(f"Item with ID {item_id} not found in priority queue.")

        # Update DB state
        updated_item = self.repo.update_priority(item_id, valid_priority)

        # Update map state
        self._items[item_id] = updated_item

        # Push updated entries into heaps (old entries discarded lazily)
        heapq.heappush(self._min_heap, (updated_item.priority, updated_item.sequence_number, item_id))
        heapq.heappush(self._max_heap, (-updated_item.priority, updated_item.sequence_number, item_id))

        return updated_item

    def delete(self, item_id: int) -> PriorityQueueItem:
        """
        Deletes an arbitrary item from the queue by ID. Persists deletion to PostgreSQL.

        Args:
            item_id: Unique database ID of the item to delete.

        Returns:
            PriorityQueueItem: The deleted item.

        Raises:
            ItemNotFoundError: If item_id does not exist.
        """
        if item_id not in self._items:
            raise ItemNotFoundError(f"Item with ID {item_id} not found in priority queue.")

        item = self._items[item_id]

        # Delete from PostgreSQL repository
        self.repo.delete(item_id)

        # Remove from in-memory dictionary (heaps cleaned lazily)
        del self._items[item_id]

        return item

    def is_empty(self) -> bool:
        """
        Checks whether the priority queue is empty.

        Returns:
            bool: True if queue has no items, False otherwise.
        """
        return len(self._items) == 0

    # --------------------------------------------------------------------------
    # AUXILIARY UTILITY METHODS
    # --------------------------------------------------------------------------

    def size(self) -> int:
        """Returns total number of items currently in queue."""
        return len(self._items)

    def get_item(self, item_id: int) -> PriorityQueueItem:
        """Fetches item by ID without removing it."""
        if item_id not in self._items:
            raise ItemNotFoundError(f"Item with ID {item_id} not found in priority queue.")
        return self._items[item_id]

    def clear(self) -> None:
        """Clears all items from both PostgreSQL and memory."""
        self.repo.clear()
        self._items.clear()
        self._min_heap.clear()
        self._max_heap.clear()

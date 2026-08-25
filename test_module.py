"""
test_module.py - Comprehensive Unit and Integration Test Suite for Persistent Priority Queue

Includes tests for:
- All 7 core public operations (insert, extract_min, extract_max, peek, update, delete, is_empty)
- Duplicate priority handling & FIFO sequence tie-breaking
- Duplicate value handling
- Negative and zero priorities
- Persistence and state recovery across queue object instantiations
- Exception and edge case handling
"""

import math
import pytest
from module import (
    DatabaseError,
    EmptyQueueError,
    InvalidPriorityError,
    ItemNotFoundError,
    PersistentPriorityQueue,
    PriorityQueueItem,
)


@pytest.fixture
def queue():
    """Fixture providing a clean, initialized PersistentPriorityQueue instance."""
    pq = PersistentPriorityQueue()
    pq.clear()
    yield pq
    pq.clear()


# ==============================================================================
# 1. CORE API METHOD TESTS
# ==============================================================================

def test_insert(queue):
    """Test inserting items and verifying return value structure."""
    assert queue.is_empty()
    item1 = queue.insert("Task A", 10.0)
    
    assert isinstance(item1, PriorityQueueItem)
    assert item1.id is not None
    assert item1.value == "Task A"
    assert item1.priority == 10.0
    assert item1.sequence_number > 0
    assert not queue.is_empty()
    assert queue.size() == 1


def test_extract_min(queue):
    """Test extract_min returns items in ascending priority order."""
    queue.insert("Low Priority Task", 100.0)
    queue.insert("High Priority Task", 1.0)
    queue.insert("Medium Priority Task", 50.0)

    min1 = queue.extract_min()
    assert min1.value == "High Priority Task"
    assert min1.priority == 1.0

    min2 = queue.extract_min()
    assert min2.value == "Medium Priority Task"
    assert min2.priority == 50.0

    min3 = queue.extract_min()
    assert min3.value == "Low Priority Task"
    assert min3.priority == 100.0

    assert queue.is_empty()


def test_extract_max(queue):
    """Test extract_max returns items in descending priority order."""
    queue.insert("Low Priority Task", 100.0)
    queue.insert("High Priority Task", 1.0)
    queue.insert("Medium Priority Task", 50.0)

    max1 = queue.extract_max()
    assert max1.value == "Low Priority Task"
    assert max1.priority == 100.0

    max2 = queue.extract_max()
    assert max2.value == "Medium Priority Task"
    assert max2.priority == 50.0

    max3 = queue.extract_max()
    assert max3.value == "High Priority Task"
    assert max3.priority == 1.0

    assert queue.is_empty()


def test_peek(queue):
    """Test peek operation returns top item without removing it."""
    item1 = queue.insert("Task 1", 10.0)
    item2 = queue.insert("Task 2", 2.0)
    item3 = queue.insert("Task 3", 50.0)

    # Default peek (min_heap=True)
    peek_min = queue.peek()
    assert peek_min.id == item2.id
    assert peek_min.priority == 2.0
    assert queue.size() == 3  # Size unchanged

    # Explicit peek max
    peek_max = queue.peek(min_heap=False)
    assert peek_max.id == item3.id
    assert peek_max.priority == 50.0
    assert queue.size() == 3


def test_update_priority(queue):
    """Test updating item priority upward and downward."""
    item1 = queue.insert("Task A", 10.0)
    item2 = queue.insert("Task B", 20.0)

    # Update item2 to have higher min-priority than item1
    updated_item2 = queue.update(item2.id, 5.0)
    assert updated_item2.priority == 5.0
    assert queue.peek(min_heap=True).id == item2.id

    # Update item2 priority downward
    updated_item2_down = queue.update(item2.id, 30.0)
    assert updated_item2_down.priority == 30.0
    assert queue.peek(min_heap=True).id == item1.id


def test_delete(queue):
    """Test deleting arbitrary items from the queue."""
    item1 = queue.insert("Task 1", 5.0)
    item2 = queue.insert("Task 2", 10.0)
    item3 = queue.insert("Task 3", 15.0)

    # Delete middle item
    deleted = queue.delete(item2.id)
    assert deleted.id == item2.id
    assert queue.size() == 2

    # Verify item2 cannot be updated or deleted again
    with pytest.raises(ItemNotFoundError):
        queue.delete(item2.id)

    # Verify min and max extraction skip deleted item
    assert queue.extract_min().id == item1.id
    assert queue.extract_max().id == item3.id
    assert queue.is_empty()


def test_is_empty(queue):
    """Test is_empty status during insertions and deletions."""
    assert queue.is_empty()
    item = queue.insert("Sample", 1.0)
    assert not queue.is_empty()
    queue.delete(item.id)
    assert queue.is_empty()


# ==============================================================================
# 2. DUPLICATE AND EDGE CASE HANDLING
# ==============================================================================

def test_duplicate_priorities_fifo_order(queue):
    """Test deterministic FIFO tie-breaking for duplicate priorities."""
    item1 = queue.insert("First Priority 5 Task", 5.0)
    item2 = queue.insert("Second Priority 5 Task", 5.0)
    item3 = queue.insert("Third Priority 5 Task", 5.0)

    # Min extraction should follow insertion sequence
    ext1 = queue.extract_min()
    assert ext1.id == item1.id
    assert ext1.value == "First Priority 5 Task"

    ext2 = queue.extract_min()
    assert ext2.id == item2.id

    ext3 = queue.extract_min()
    assert ext3.id == item3.id


def test_duplicate_values(queue):
    """Test that identical string values with different IDs co-exist."""
    item1 = queue.insert("Duplicate Payload", 10.0)
    item2 = queue.insert("Duplicate Payload", 2.0)

    assert item1.id != item2.id
    assert queue.extract_min().id == item2.id
    assert queue.extract_min().id == item1.id


def test_negative_and_zero_priorities(queue):
    """Test priority queue with negative and zero floating-point priorities."""
    item_neg = queue.insert("Negative Priority", -10.5)
    item_zero = queue.insert("Zero Priority", 0.0)
    item_pos = queue.insert("Positive Priority", 10.5)

    assert queue.extract_min().id == item_neg.id
    assert queue.extract_min().id == item_zero.id
    assert queue.extract_min().id == item_pos.id


def test_mixed_min_max_extractions(queue):
    """Test alternating between extract_min and extract_max."""
    queue.insert("Item 1", 10)
    queue.insert("Item 2", 20)
    queue.insert("Item 3", 30)
    queue.insert("Item 4", 40)

    assert queue.extract_min().value == "Item 1"
    assert queue.extract_max().value == "Item 4"
    assert queue.extract_min().value == "Item 2"
    assert queue.extract_max().value == "Item 3"
    assert queue.is_empty()


# ==============================================================================
# 3. PERSISTENCE TESTS
# ==============================================================================

def test_persistence_across_restarts(queue):
    """Test state recovery from PostgreSQL after Python queue instance destruction."""
    item1 = queue.insert("Persisted 1", 1.0)
    item2 = queue.insert("Persisted 2", 5.0)
    item3 = queue.insert("Persisted 3", 10.0)

    # Destroy in-memory queue reference
    del queue

    # Re-instantiate queue connecting to same PostgreSQL database
    new_queue = PersistentPriorityQueue()
    assert new_queue.size() == 3

    # Verify ordering and operations continue seamlessly
    assert new_queue.extract_min().id == item1.id
    assert new_queue.extract_max().id == item3.id
    assert new_queue.size() == 1
    assert new_queue.peek().id == item2.id

    new_queue.clear()


# ==============================================================================
# 4. EXCEPTION AND ERROR HANDLING TESTS
# ==============================================================================

def test_empty_queue_exceptions(queue):
    """Test EmptyQueueError raised when popping/peeking empty queue."""
    with pytest.raises(EmptyQueueError):
        queue.extract_min()

    with pytest.raises(EmptyQueueError):
        queue.extract_max()

    with pytest.raises(EmptyQueueError):
        queue.peek()


def test_invalid_item_id_exceptions(queue):
    """Test ItemNotFoundError raised on non-existent IDs."""
    with pytest.raises(ItemNotFoundError):
        queue.update(99999, 1.0)

    with pytest.raises(ItemNotFoundError):
        queue.delete(99999)


def test_invalid_priority_exceptions(queue):
    """Test InvalidPriorityError raised on non-numeric or infinite priorities."""
    with pytest.raises(InvalidPriorityError):
        queue.insert("Bad Priority", "not_a_number")

    with pytest.raises(InvalidPriorityError):
        queue.insert("NaN Priority", float("nan"))

    with pytest.raises(InvalidPriorityError):
        queue.insert("Inf Priority", float("inf"))

    with pytest.raises(InvalidPriorityError):
        queue.insert("None Priority", None)

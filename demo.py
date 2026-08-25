"""
demo.py - Interactive CLI Demonstration for Persistent Priority Queue

Executes step-by-step priority queue operations, demonstrating persistence,
dual-heap min/max extraction, duplicate priority handling, and error handling.
"""

from module import (
    EmptyQueueError,
    ItemNotFoundError,
    PersistentPriorityQueue,
)


def print_separator(title: str):
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def main():
    print_separator("PERSISTENT PRIORITY QUEUE DEMO")
    
    # Initialize Persistent Priority Queue
    print("1. Connecting to PostgreSQL and initializing queue...")
    pq = PersistentPriorityQueue()
    
    # Clear any residual data for a clean demo
    pq.clear()
    print(f"   Queue cleared. Initial is_empty() -> {pq.is_empty()}, size -> {pq.size()}")

    # --------------------------------------------------------------------------
    # INSERTION DEMO
    # --------------------------------------------------------------------------
    print_separator("2. Inserting Items with Priorities")
    
    item_a = pq.insert("Fix critical server crash", 1.0)
    print(f"   Inserted: ID={item_a.id}, Value='{item_a.value}', Priority={item_a.priority}")

    item_b = pq.insert("Send weekly newsletter", 5.0)
    print(f"   Inserted: ID={item_b.id}, Value='{item_b.value}', Priority={item_b.priority}")

    item_c = pq.insert("Database nightly backup", 2.0)
    print(f"   Inserted: ID={item_c.id}, Value='{item_c.value}', Priority={item_c.priority}")

    item_d = pq.insert("System security audit", 5.0)  # Duplicate priority
    print(f"   Inserted: ID={item_d.id}, Value='{item_d.value}', Priority={item_d.priority} (Duplicate Priority)")

    print(f"\n   Current Queue Size: {pq.size()}")

    # --------------------------------------------------------------------------
    # PEEK DEMO
    # --------------------------------------------------------------------------
    print_separator("3. Peeking Min and Max Items")
    
    min_peek = pq.peek(min_heap=True)
    print(f"   peek(min_heap=True)  -> ID={min_peek.id}, Value='{min_peek.value}', Priority={min_peek.priority}")

    max_peek = pq.peek(min_heap=False)
    print(f"   peek(min_heap=False) -> ID={max_peek.id}, Value='{max_peek.value}', Priority={max_peek.priority}")

    # --------------------------------------------------------------------------
    # UPDATE DEMO
    # --------------------------------------------------------------------------
    print_separator("4. Updating Priority (Upward & Downward)")
    
    print(f"   Updating ID={item_b.id} ('{item_b.value}') priority from 5.0 -> 0.5 (Highest priority now!)...")
    updated_b = pq.update(item_b.id, 0.5)
    print(f"   Updated: ID={updated_b.id}, Priority={updated_b.priority}")

    new_min_peek = pq.peek(min_heap=True)
    print(f"   New peek(min_heap=True) -> ID={new_min_peek.id}, Value='{new_min_peek.value}', Priority={new_min_peek.priority}")

    # --------------------------------------------------------------------------
    # DELETE DEMO
    # --------------------------------------------------------------------------
    print_separator("5. Deleting Arbitrary Item")
    
    print(f"   Deleting ID={item_c.id} ('{item_c.value}')...")
    deleted_c = pq.delete(item_c.id)
    print(f"   Deleted Item: ID={deleted_c.id}, Value='{deleted_c.value}'")
    print(f"   Current Queue Size: {pq.size()}")

    # --------------------------------------------------------------------------
    # PERSISTENCE RECOVERY DEMO
    # --------------------------------------------------------------------------
    print_separator("6. Simulating Application Restart & Database State Recovery")
    
    print("   Destroying in-memory Python object `pq`...")
    del pq
    
    print("   Re-instantiating `PersistentPriorityQueue()` from PostgreSQL state...")
    pq_reloaded = PersistentPriorityQueue()
    print(f"   Restored Queue Size: {pq_reloaded.size()}")

    # --------------------------------------------------------------------------
    # EXTRACTION DEMO (MIN & MAX)
    # --------------------------------------------------------------------------
    print_separator("7. Extracting Items (Min & Max)")
    
    extracted_min = pq_reloaded.extract_min()
    print(f"   extract_min() -> ID={extracted_min.id}, Value='{extracted_min.value}', Priority={extracted_min.priority}")

    extracted_max = pq_reloaded.extract_max()
    print(f"   extract_max() -> ID={extracted_max.id}, Value='{extracted_max.value}', Priority={extracted_max.priority}")

    extracted_last = pq_reloaded.extract_min()
    print(f"   extract_min() -> ID={extracted_last.id}, Value='{extracted_last.value}', Priority={extracted_last.priority}")

    # --------------------------------------------------------------------------
    # EMPTY QUEUE CHECK & EXCEPTION DEMO
    # --------------------------------------------------------------------------
    print_separator("8. Verifying Empty Queue Behavior")
    
    print(f"   is_empty() -> {pq_reloaded.is_empty()}")
    
    try:
        pq_reloaded.extract_min()
    except EmptyQueueError as e:
        print(f"   Caught Expected EmptyQueueError: {e}")

    try:
        pq_reloaded.update(99999, 10.0)
    except ItemNotFoundError as e:
        print(f"   Caught Expected ItemNotFoundError: {e}")

    print_separator("DEMO COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()

# SDE Interview Notes: Persistent Priority Queue

This document serves as an exhaustive interview preparation guide for discussing the technical architecture, data structures, algorithms, PostgreSQL persistence, and design tradeoffs of this project.

---

## 1. Core Data Structures & Algorithms

### Q1: What is a Priority Queue?
A **Priority Queue** is an Abstract Data Type (ADT) similar to a regular queue or stack, but where each element has an associated "priority". In a priority queue:
- An element with high priority is served before an element with low priority.
- If two elements have the same priority, they are served according to their sequence order (FIFO tie-breaking).

### Q2: What is a Binary Heap?
A **Binary Heap** is a complete binary tree that satisfies the **heap property**:
- **Min-Heap Property**: The key at the root must be minimum among all keys present in its binary heap. The same property must be recursively true for all nodes in the binary tree.
- **Max-Heap Property**: The key at the root must be maximum among all keys present in its binary heap.
- Because it is a complete binary tree, it can be efficiently represented as a contiguous array/list in memory where for an element at index $i$:
  - Left Child: $2i + 1$
  - Right Child: $2i + 2$
  - Parent: $\lfloor (i - 1) / 2 \rfloor$

### Q3: Min-Heap vs. Max-Heap
- **Min-Heap**: Enables $O(1)$ access to the smallest element. Used when smaller numeric values represent higher priority (e.g. OS task scheduling with priority levels 0..N).
- **Max-Heap**: Enables $O(1)$ access to the largest element. Used when larger numeric values represent higher priority (e.g. high-yield transaction ordering).

---

## 2. System Architecture & Design Choices

### Q4: Why did we choose a Dual Binary Heap with Lazy Deletion?
#### The Challenge:
Supporting both `extract_min()` and `extract_max()` in $O(\log N)$ time while also supporting arbitrary `update()` and `delete()` operations by ID.

#### Alternative Approaches Evaluated:
1. **Single Min-Heap with $O(N)$ linear scan for max**:
   - `extract_min()` is $O(\log N)$, but `extract_max()` takes $O(N)$ because the maximum element can be at any leaf node.
2. **Min-Max Heap (Interval Heap / Fibonacci Heap)**:
   - Complex pointer structures in Python, harder to maintain and explain clearly in a 45-minute interview.
3. **Dual Binary Heap + Authoritative State Map + Lazy Deletion (Chosen Solution)**:
   - **`items_dict` (Hash Map)**: Stores `item_id -> PriorityQueueItem`. Gives $O(1)$ lookup for `update` and `delete`.
   - **`min_heap`**: Min-priority binary heap storing tuples `(priority, sequence_number, item_id)`.
   - **`max_heap`**: Max-priority binary heap storing tuples `(-priority, sequence_number, item_id)`.
   - **Lazy Deletion**: When an item is updated or deleted, it is updated/removed in `items_dict` ($O(1)$) and PostgreSQL ($O(\log N)$ DB index write). The stale entries in `min_heap` and `max_heap` remain in memory and are discarded lazily during pop/peek operations whenever the top tuple's priority or presence does not match `items_dict`.

### Q5: How do the Core Operations Work?

| Operation | Steps | Time Complexity |
| :--- | :--- | :--- |
| `insert(val, priority)` | 1. Insert into PostgreSQL via `INSERT INTO ... RETURNING` ($O(\log N)$ DB index update).<br>2. Store `PriorityQueueItem` in `_items` map ($O(1)$).<br>3. Push tuple onto `_min_heap` and `_max_heap` ($O(\log N)$). | $O(\log N)$ |
| `extract_min()` | 1. Clean stale top entries from `_min_heap` ($O(\log N)$ amortized).<br>2. Pop root tuple from `_min_heap` ($O(\log N)$).<br>3. Delete item from PostgreSQL ($O(\log N)$ DB).<br>4. Remove `item_id` from `_items` map ($O(1)$). | $O(\log N)$ amortized |
| `extract_max()` | 1. Clean stale top entries from `_max_heap` ($O(\log N)$ amortized).<br>2. Pop root tuple from `_max_heap` ($O(\log N)$).<br>3. Delete item from PostgreSQL ($O(\log N)$ DB).<br>4. Remove `item_id` from `_items` map ($O(1)$). | $O(\log N)$ amortized |
| `peek(min_heap)` | 1. Clean stale top entries from min or max heap.<br>2. Return root item without popping. | $O(1)$ amortized |
| `update(id, priority)`| 1. Execute SQL `UPDATE` query ($O(\log N)$ DB).<br>2. Update item in `_items` map ($O(1)$).<br>3. Push new tuple into `_min_heap` and `_max_heap` ($O(\log N)$). Old tuples will be lazily skipped later. | $O(\log N)$ |
| `delete(id)` | 1. Execute SQL `DELETE` query ($O(\log N)$ DB).<br>2. Remove item from `_items` map ($O(1)$). Stale tuples lazily cleaned during subsequent pops. | $O(1)$ memory + $O(\log N)$ DB |
| `is_empty()` | Return `len(_items) == 0`. | $O(1)$ |

---

## 3. Persistence & Database Design

### Q6: How does Persistence & Application Recovery work?
- All state changes (`insert`, `update`, `delete`, `extract_min`, `extract_max`) mutate PostgreSQL first.
- On application restart:
  1. `PersistentPriorityQueue.__init__()` executes `fetch_all()` from PostgreSQL.
  2. Loads items into `_items` map.
  3. Rebuilds `_min_heap` and `_max_heap` in $O(N)$ time using `heapq.heapify()`.

### Q7: Why PostgreSQL?
- **ACID Compliance**: Guarantees durable storage and transaction rollback if application fails midway.
- **Relational Schema**: Structured mapping of `id`, `value`, `priority`, `sequence_number`, and `created_at`.
- **Indexing**: `(priority, sequence_number)` index allows fast database recovery and SQL queries.

### Q8: Transaction & Consistency Strategy
- **Database First, Memory Second**:
  - Perform SQL transaction inside `with conn.transaction():`.
  - If database operation throws an exception, the in-memory state is NOT modified.
  - Prevents memory-database state desynchronization.

---

## 4. Handling Edge Cases & Tie-Breaking

### Q9: How are Duplicate Priorities Handled?
- When two items have equal priority (e.g. `priority = 5.0`), tie-breaking is performed deterministically using `sequence_number`.
- `sequence_number` is a PostgreSQL `BIGSERIAL` auto-incrementing counter.
- In `_min_heap`: `(priority, sequence_number, item_id)`. Smaller `sequence_number` (inserted earlier) comes first (FIFO).
- In `_max_heap`: `(-priority, sequence_number, item_id)`. Higher priority comes first; for equal priorities, smaller `sequence_number` comes first (FIFO).

### Q10: How are Stale Heap Entries Handled?
- When an item is deleted or updated, its old heap tuple remains in `_min_heap` and `_max_heap`.
- The `_clean_min_heap()` and `_clean_max_heap()` functions run before `peek()`, `extract_min()`, and `extract_max()`.
- An entry is discarded if:
  1. `item_id not in _items` (item was deleted).
  2. `item.priority != stored_priority` (item priority was updated).

---

## 5. Summary Complexity Matrix

| Operation | Heap Time | DB Time | Overall Time | Space Complexity |
| :--- | :--- | :--- | :--- | :--- |
| `insert` | $O(\log N)$ | $O(\log N)$ | $O(\log N)$ | $O(1)$ |
| `extract_min` | $O(\log N)$ amortized | $O(\log N)$ | $O(\log N)$ amortized | $O(1)$ |
| `extract_max` | $O(\log N)$ amortized | $O(\log N)$ | $O(\log N)$ amortized | $O(1)$ |
| `peek` | $O(1)$ amortized | $O(1)$ | $O(1)$ amortized | $O(1)$ |
| `update` | $O(\log N)$ | $O(\log N)$ | $O(\log N)$ | $O(1)$ |
| `delete` | $O(1)$ | $O(\log N)$ | $O(\log N)$ | $O(1)$ |
| `is_empty` | $O(1)$ | $O(1)$ | $O(1)$ | $O(1)$ |
| `__init__` / Restore | $O(N)$ heapify | $O(N)$ fetch | $O(N)$ | $O(N)$ |

---

## 6. Interviewer Q&A Practice

**Interviewer**: *"Why not just use `SELECT * FROM items ORDER BY priority ASC LIMIT 1` in PostgreSQL instead of maintaining in-memory heaps?"*  
**Answer**: *"Relying solely on PostgreSQL `ORDER BY LIMIT 1` turns every queue operation into a round-trip database query with index traversal or table scanning. In high-throughput applications, maintaining an in-memory dual binary heap reduces memory lookup time to $O(1)$ or $O(\log N)$, enabling ultra-fast peeks and queue state management while using PostgreSQL purely for ACID durability and crash recovery."*

**Interviewer**: *"What happens if many updates occur and the heap accumulates many stale entries?"*  
**Answer**: *"Because lazy deletion pops stale entries only when they reach the root during extraction or peeking, space overhead remains bounded by $O(U)$ where $U$ is the total number of insert/update operations. If memory growth becomes an issue, a periodic heap cleanup or rebuild (calling `heapify`) can be triggered to prune all stale entries in $O(N)$ time."*

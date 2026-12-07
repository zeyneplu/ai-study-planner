"""A built-in demo course so the app can be tried without an API key.

The demo course is a fixed, hand-written extraction of DEMO_SYLLABUS. The app labels it
as a demo wherever it is shown; it is never presented as parsed from the user's files.
"""

from .syllabus import Course

DEMO_SYLLABUS = '# CS 201: Data Structures and Algorithms (Spring 2027)\n\nInstructor: Dr. A. Example. Lectures Mon/Wed 10:00-11:30.\n\n## Schedule\n- Week 1-2: Asymptotic analysis and Big-O\n- Week 3-4: Linked lists, stacks and queues\n- Week 5-6: Trees and binary search trees\n- Week 7-8: Heaps and priority queues\n- Week 9-11: Graphs: BFS, DFS, shortest paths\n- Week 12-13: Dynamic programming\n\n## Assessment\n- Problem set 1 (Big-O, lists): due 2027-02-12, 10%\n- Midterm exam (weeks 1-6): 2027-03-10, 30%\n- Problem set 2 (graphs): due 2027-04-09, 10%\n- Final exam (cumulative, emphasis on graphs and DP): 2027-05-14, 50%\n'

_DEMO_COURSE = {
    "title": "CS 201: Data Structures and Algorithms",
    "topics": [
        {
            "name": "Asymptotic analysis",
            "weight": 2
        },
        {
            "name": "Linked lists, stacks and queues",
            "weight": 2
        },
        {
            "name": "Trees and BSTs",
            "weight": 2
        },
        {
            "name": "Heaps",
            "weight": 2
        },
        {
            "name": "Graphs",
            "weight": 3
        },
        {
            "name": "Dynamic programming",
            "weight": 2
        }
    ],
    "assessments": [
        {
            "title": "Midterm exam",
            "kind": "exam",
            "due": "2027-03-10",
            "weight": 30,
            "topics": [
                "Asymptotic analysis",
                "Linked lists, stacks and queues",
                "Trees and BSTs"
            ]
        },
        {
            "title": "Final exam",
            "kind": "exam",
            "due": "2027-05-14",
            "weight": 50,
            "topics": [
                "graphs",
                "Dynamic programming"
            ]
        }
    ]
}


def demo_course() -> Course:
    return Course.model_validate(_DEMO_COURSE)


# Hand-written demo questions for the demo course: two per topic and level (1-5).
# Used in mock mode only, and labelled in the app as hand-written, not AI-generated.
_A, _L, _T, _H, _G, _D = (
    "Asymptotic analysis", "Linked lists, stacks and queues", "Trees and BSTs",
    "Heaps", "Graphs", "Dynamic programming",
)
_BANK = [
    (_A, 1, "In Big-O notation, what does O(1) mean?",
     ["Running time grows linearly with input size", "Running time is bounded by a constant, whatever the input size",
      "The algorithm runs exactly once", "The algorithm uses a single variable"], 1,
     "O(1) is constant time: the cost is bounded by a constant that does not depend on n."),
    (_A, 2, "Which of these grows fastest as n becomes large?", ["n log n", "n^2", "2^n", "n^3"], 2,
     "Exponential growth (2^n) eventually exceeds every polynomial, such as n^3."),
    (_A, 3, "A loop runs with i = 1, 2, 4, 8, ... while i < n. How many iterations does it make, asymptotically?",
     ["O(n)", "O(log n)", "O(sqrt n)", "O(n log n)"], 1,
     "i doubles each time, so it reaches n after about log2(n) iterations."),
    (_A, 4, "Outer loop i = 0..n-1, inner loop j = i..n-1, constant work inside. What is the running time?",
     ["O(n)", "O(n log n)", "O(n^2)", "O(n^3)"], 2,
     "The inner loop runs n + (n-1) + ... + 1 = n(n+1)/2 times in total, which is O(n^2)."),
    (_A, 5, "Using the master theorem, what is the solution of T(n) = 4T(n/2) + n?",
     ["Θ(n log n)", "Θ(n)", "Θ(n^2 log n)", "Θ(n^2)"], 3,
     "a = 4, b = 2, so n^(log2 4) = n^2 grows faster than f(n) = n: case 1 gives Θ(n^2)."),
    (_L, 1, "Which structure removes items in last-in, first-out (LIFO) order?",
     ["Stack", "Queue", "Hash table", "Binary search tree"], 0,
     "A stack pops the most recently pushed item first."),
    (_L, 2, "In a singly linked list with only a head pointer, what does inserting at the front cost?",
     ["O(n)", "O(log n)", "O(n log n)", "O(1)"], 3,
     "Create a node, point it at the old head, and update head: a constant number of steps."),
    (_L, 3, "You push 1, 2, 3 onto an empty stack, pop once, then push 4. What does the next pop return?",
     ["3", "2", "4", "1"], 2,
     "After the first pop the stack holds 1, 2; pushing 4 puts 4 on top, so 4 is popped next."),
    (_L, 4, "A queue is built from two stacks: enqueue pushes onto 'in'; dequeue pops from 'out', first moving "
            "everything from 'in' to 'out' if 'out' is empty. What is the amortised cost per operation?",
     ["O(1)", "O(log n)", "O(n)", "O(n^2)"], 0,
     "Each element is pushed and popped at most twice in total, so the cost averages to O(1)."),
    (_L, 5, "Floyd's cycle detection moves a slow pointer 1 step and a fast pointer 2 steps at a time. "
            "If the pointers meet, what does that prove?",
     ["The list has an even length", "The list contains a cycle", "The middle node has been found",
      "The list is sorted"], 1,
     "Without a cycle the fast pointer reaches the end of the list; it can only catch the slow one inside a cycle."),
    (_T, 1, "In a binary search tree, where are keys smaller than a node's key stored?",
     ["In its left subtree", "In its right subtree", "In its parent", "In any leaf"], 0,
     "The BST property: smaller keys go left, larger keys go right."),
    (_T, 2, "Which traversal of a BST visits the keys in sorted order?",
     ["Pre-order", "Post-order", "In-order", "Level-order"], 2,
     "In-order visits left subtree, node, right subtree, which follows key order in a BST."),
    (_T, 3, "Keys 5, 3, 8, 1, 4 are inserted in that order into an empty BST. What is its height "
            "(number of edges on the longest root-to-leaf path)?",
     ["1", "2", "3", "4"], 1,
     "5 is the root, 3 and 8 its children, 1 and 4 children of 3: the longest path 5-3-1 has 2 edges."),
    (_T, 4, "Inserting n keys in sorted order into a plain, unbalanced BST makes a search cost...",
     ["O(log n)", "O(1)", "O(n log n)", "O(n)"], 3,
     "Each key becomes the right child of the previous one, so the tree is a chain of length n."),
    (_T, 5, "When deleting a BST node that has two children, which key usually replaces it?",
     ["Its in-order successor, the smallest key in its right subtree", "Its parent's key", "The root's key",
      "The largest key in its right subtree"], 0,
     "The in-order successor is larger than everything on the left and smaller than the rest of the right "
     "subtree, so the BST property still holds."),
    (_H, 1, "In a min-heap, where is the smallest element?",
     ["At a leaf", "At the root", "At the last array position", "Anywhere in the heap"], 1,
     "Every parent is no larger than its children, so the minimum is at the root."),
    (_H, 2, "In a binary heap stored in an array with the root at index 0, what are the children of index i?",
     ["2i and 2i+1", "i+1 and i+2", "2i+1 and 2i+2", "i/2 and i/2+1"], 2,
     "With 0-based indexing the children of i are 2i+1 and 2i+2, and the parent is (i-1)//2."),
    (_H, 3, "What does removing the minimum from a binary min-heap with n elements cost?",
     ["O(1)", "O(n)", "O(n log n)", "O(log n)"], 3,
     "Move the last element to the root and sift it down: at most the height of the heap, O(log n)."),
    (_H, 4, "Building a binary heap from n unsorted items with bottom-up heapify takes...",
     ["O(n)", "O(n log n)", "O(log n)", "O(n^2)"], 0,
     "Most nodes are near the bottom and sift down only a little; the total work sums to O(n)."),
    (_H, 5, "You need the k largest items of a stream of n items using O(k) memory. What is the standard approach?",
     ["A max-heap of all n items", "A stack of size k",
      "A min-heap of size k, replacing its root when a larger item arrives", "A sorted linked list of all n items"], 2,
     "The root of the size-k min-heap is the smallest of the current top k; total time O(n log k)."),
    (_G, 1, "Breadth-first search keeps track of the vertices to visit next in which data structure?",
     ["A stack", "A queue", "A priority queue", "A hash table"], 1,
     "BFS visits vertices in first-in, first-out order, layer by layer."),
    (_G, 2, "Which algorithm finds shortest paths, counted in edges, in an unweighted graph?",
     ["Depth-first search", "Topological sort", "Prim's algorithm", "Breadth-first search"], 3,
     "BFS reaches every vertex first along a path with the fewest edges."),
    (_G, 3, "What is the running time of BFS on a graph with V vertices and E edges stored as adjacency lists?",
     ["O(V + E)", "O(V^2)", "O(V E)", "O(E log V)"], 0,
     "Each vertex is enqueued once and each adjacency list is scanned once."),
    (_G, 4, "Why can Dijkstra's algorithm give wrong answers when some edge weights are negative?",
     ["It cannot handle cycles", "Its priority queue cannot store negative numbers",
      "A vertex can be finalised before a cheaper path through a negative edge is found",
      "It only works on undirected graphs"], 2,
     "Dijkstra assumes a finalised distance can never improve, which negative edges break."),
    (_G, 5, "A directed graph has a topological order if and only if...",
     ["it is strongly connected", "every vertex has in-degree at most 1", "it has fewer edges than vertices",
      "it has no directed cycle"], 3,
     "A cycle makes every ordering violate some edge; without cycles, repeatedly removing a source works."),
    (_D, 1, "Dynamic programming is most useful when a problem has...",
     ["overlapping subproblems and optimal substructure", "no recursive structure", "only one possible solution",
      "randomly ordered input"], 0,
     "DP saves work by solving each shared subproblem once and building optimal answers from optimal parts."),
    (_D, 2, "What does memoization do?",
     ["Sorts the input first", "Stores the results of subproblems so each is computed only once",
      "Replaces recursion with an explicit stack", "Splits the input in half"], 1,
     "A memo table caches each subproblem's answer, so repeated calls return immediately."),
    (_D, 3, "Naive recursive Fibonacci takes exponential time. With memoization, computing F(n) takes...",
     ["O(2^n)", "O(n^2)", "O(n)", "O(log n)"], 2,
     "Each of F(0)..F(n) is computed once with O(1) work."),
    (_D, 4, "Coins {1, 3, 4}, amount 6. What is the minimum number of coins?", ["2", "3", "4", "6"], 0,
     "3 + 3 uses 2 coins; the greedy choice 4 + 1 + 1 uses 3, which is why this needs DP."),
    (_D, 5, "Longest common subsequence of strings of lengths m and n with the standard DP table: time and space?",
     ["O(m + n) time, O(1) space", "O(m log n) time, O(n) space", "O(2^(m+n)) time, O(m + n) space",
      "O(mn) time, O(mn) space"], 3,
     "The table has (m+1)(n+1) cells, each filled in O(1)."),
    # --- second question per topic and level ---
    (_A, 1, "What does it mean to say an algorithm runs in O(n) time?",
     ["Its running time grows at most in proportion to n for large inputs", "It always takes exactly n steps",
      "It takes n seconds", "It can never finish in fewer than n steps"], 0,
     "Big-O is an upper bound on growth: at most some constant times n once n is large."),
    (_A, 2, "Which is the standard simplified, tight Big-O bound for 3n^2 + 10n + 7?",
     ["O(n)", "O(n^3)", "O(n^2)", "O(3n^2 + 10n + 7)"], 2,
     "Drop constant factors and lower-order terms: the n^2 term dominates."),
    (_A, 3, "How many comparisons does binary search on a sorted array of n items make in the worst case?",
     ["O(n)", "O(1)", "O(n log n)", "O(log n)"], 3,
     "Each comparison halves the remaining range, so about log2(n) steps are enough."),
    (_A, 4, "A dynamic array doubles its capacity whenever it is full. What is the amortised cost of one append?",
     ["O(1)", "O(log n)", "O(n)", "O(n^2)"], 0,
     "Over n appends the copies total n/2 + n/4 + ... < n elements, so the average per append is constant."),
    (_A, 5, "What is the solution of the recurrence T(n) = T(n/2) + n?",
     ["Θ(log n)", "Θ(n)", "Θ(n log n)", "Θ(n^2)"], 1,
     "The work is n + n/2 + n/4 + ... < 2n, a geometric series dominated by the first term."),
    (_L, 1, "Which structure removes items in first-in, first-out (FIFO) order?",
     ["Stack", "Binary heap", "Hash table", "Queue"], 3,
     "A queue removes the item that has waited longest."),
    (_L, 2, "What does reaching the k-th element of a singly linked list cost?",
     ["O(1)", "O(k)", "O(log k)", "O(k^2)"], 1,
     "There is no index: you follow k next-pointers from the head."),
    (_L, 3, "Which data structure is the natural choice for checking that brackets such as ( [ { } ] ) are balanced?",
     ["A queue", "A min-heap", "A stack", "A hash set"], 2,
     "Push each opening bracket; a closing bracket must match the most recently opened one, which is on top."),
    (_L, 4, "You hold only a pointer to a node in the middle of a singly linked list (not the tail). "
            "How can you delete it in O(1)?",
     ["Copy the next node's value into it, then unlink the next node", "Walk from the head to find its predecessor",
      "Set its next pointer to null", "It cannot be done in O(1)"], 0,
     "Overwriting the node with its successor and removing the successor has the same effect as deleting it."),
    (_L, 5, "A queue in a circular buffer uses head and tail indices. Why do many implementations keep one slot "
            "empty or store a separate size counter?",
     ["To make enqueue O(1)", "To tell a full queue from an empty one: otherwise head == tail in both cases",
      "To stop the indices overflowing", "To keep the elements sorted"], 1,
     "With every slot usable, head == tail would mean both 'empty' and 'full'."),
    (_T, 1, "How many children can a node in a binary tree have at most?", ["1", "3", "2", "Any number"], 2,
     "Binary means at most two: a left child and a right child."),
    (_T, 2, "What does a search cost in a balanced BST with n keys?",
     ["O(log n)", "O(n)", "O(1)", "O(n log n)"], 0,
     "Each comparison discards about half the remaining keys; the height is O(log n)."),
    (_T, 3, "A BST is built by inserting 4, 2, 6, 1, 3 in that order. What is its pre-order traversal?",
     ["1, 2, 3, 4, 6", "4, 2, 6, 1, 3", "1, 3, 2, 6, 4", "4, 2, 1, 3, 6"], 3,
     "Pre-order visits node, left subtree, right subtree: 4, then (2, 1, 3), then 6."),
    (_T, 4, "What is the maximum number of nodes in a binary tree of height h (edges on the longest root-to-leaf path)?",
     ["2^h", "2^(h+1) - 1", "2h + 1", "h^2"], 1,
     "A full tree has 1 + 2 + 4 + ... + 2^h = 2^(h+1) - 1 nodes."),
    (_T, 5, "Why do AVL and red-black trees perform rotations?",
     ["To reduce memory use", "To make in-order traversal O(1)",
      "To keep the height O(log n), so operations stay O(log n) in the worst case",
      "To restore the sorted order of keys, which plain insertion breaks"], 2,
     "Rotations rebalance the tree without changing the in-order sequence of keys."),
    (_H, 1, "In a max-heap, how does a parent's key compare with its children's keys?",
     ["It is greater than or equal to both", "It is smaller than both", "It lies between them", "There is no rule"], 0,
     "The max-heap property: every parent is at least as large as its children."),
    (_H, 2, "What does inserting an element into a binary heap with n elements cost?",
     ["O(1)", "O(n)", "O(n log n)", "O(log n)"], 3,
     "The new element is appended and sifted up along one root path of length O(log n)."),
    (_H, 3, "The array [1, 3, 2, 7, 4] is a min-heap. What is the array after inserting 0?",
     ["[0, 1, 3, 2, 7, 4]", "[0, 3, 1, 7, 4, 2]", "[1, 3, 0, 7, 4, 2]", "[0, 1, 2, 3, 4, 7]"], 1,
     "0 is appended at index 5, swapped with its parent 2 (index 2), then with the root 1."),
    (_H, 4, "What are heapsort's running time and extra space?",
     ["O(n log n) time, O(n) space", "O(n^2) time, O(1) space", "O(n log n) time, O(1) space",
      "O(n) time, O(1) space"], 2,
     "It builds a heap in place and performs n extractions of O(log n) each."),
    (_H, 5, "Merging k sorted lists holding n items in total, using a min-heap of the k current heads, takes "
            "(tightest bound)...",
     ["O(n k)", "O(n log n)", "O(k log n)", "O(n log k)"], 3,
     "Each of the n items is pushed and popped once from a heap of size at most k."),
    (_G, 1, "In a graph, what does an edge represent?",
     ["A connection between two vertices", "A vertex with no neighbours", "The number of vertices",
      "A path that visits every vertex"], 0,
     "A graph is a set of vertices together with edges, each joining two of them."),
    (_G, 2, "How much memory does an adjacency matrix for a graph with V vertices use?",
     ["O(V)", "O(V + E)", "O(V^2)", "O(E)"], 2,
     "It stores one entry for every ordered pair of vertices, whether or not an edge exists."),
    (_G, 3, "Depth-first search is naturally implemented with which structure?",
     ["A queue", "A stack (or recursion)", "A priority queue", "A union-find"], 1,
     "DFS always continues from the most recently discovered vertex: last in, first out."),
    (_G, 4, "Which algorithm finds shortest paths from one source when some edge weights are negative "
            "(with no negative cycles)?",
     ["Dijkstra's algorithm", "Breadth-first search", "Prim's algorithm", "Bellman-Ford"], 3,
     "Bellman-Ford relaxes every edge V-1 times and never finalises a distance early."),
    (_G, 5, "Kruskal's minimum spanning tree algorithm with a union-find structure runs in...",
     ["O(E log E)", "O(V^2 log V)", "O(V + E)", "O(E V)"], 0,
     "Sorting the edges dominates; the union-find operations are nearly constant each."),
    (_D, 1, "In dynamic programming, what is a subproblem?",
     ["A bug in the recursion", "A smaller instance of the same problem whose answer is reused",
      "A problem with no solution", "The largest input the algorithm can handle"], 1,
     "DP expresses the answer in terms of answers to smaller instances and stores them."),
    (_D, 2, "What is the difference between top-down and bottom-up dynamic programming?",
     ["Top-down is always faster", "Bottom-up cannot solve optimisation problems", "They solve different subproblems",
      "Top-down recurses with memoization; bottom-up fills a table starting from the smallest subproblems"], 3,
     "Both compute the same subproblem answers; they differ in the order and in using recursion or loops."),
    (_D, 3, "In how many distinct ways can you climb 5 stairs taking 1 or 2 steps at a time?",
     ["8", "5", "10", "13"], 0,
     "ways(n) = ways(n-1) + ways(n-2): 1, 2, 3, 5, 8 for n = 1..5."),
    (_D, 4, "What is the running time of the standard DP for 0/1 knapsack with n items and capacity W?",
     ["O(n log W)", "O(n + W)", "O(n W)", "O(W^n)"], 2,
     "The table has one cell per (item, capacity) pair, each filled in constant time."),
    (_D, 5, "Why is the O(nW) knapsack DP called pseudo-polynomial?",
     ["It only works when n is small",
      "Its time depends on the value of W, which is exponential in the number of bits needed to write W",
      "It uses randomisation", "It is polynomial only on average"], 1,
     "Input size is measured in bits; doubling the bits of W squares W, so the running time is not polynomial in input size."),
]


def _demo_questions():
    from .quiz import Question

    return [Question(topic=t, difficulty=d, prompt=p, options=o, answer_index=a, explanation=e)
            for t, d, p, o, a, e in _BANK]


DEMO_QUESTIONS = _demo_questions()

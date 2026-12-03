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

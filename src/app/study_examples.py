"""Read-only examples that explain TrueCite's citation workflow."""
from __future__ import annotations

SOURCE_NAME = "Algorithms notes.pdf"
MERGE_PASSAGE = (
    "Merge sort divides the list into halves, sorts each half recursively, "
    "and combines the two sorted halves. It runs in O(n log n) time."
)
QUICK_PASSAGE = (
    "Quicksort partitions the list around a pivot, then sorts each partition. "
    "Its average running time is O(n log n) and its worst case is O(n²)."
)

EXAMPLE_CHUNKS = [
    {"source_file": SOURCE_NAME, "page_number": 4, "text": MERGE_PASSAGE, "format": "pdf"},
    {"source_file": SOURCE_NAME, "page_number": 5, "text": QUICK_PASSAGE, "format": "pdf"},
]

# Each action has an editable prompt for real materials and a fixed sample.
STUDY_PROMPTS = (
    (
        "Summarize notes",
        "Summarize the main ideas in my lecture notes.",
        "What are the main ideas in these sorting notes?",
        f"**Merge sort** sorts smaller halves and combines them in sorted order. [{SOURCE_NAME}:4]\n\n"
        f"**Quicksort** sorts partitions defined by a pivot. Both can run in O(n log n), "
        f"but the notes list O(n²) as quicksort's worst case. [{SOURCE_NAME}:4][{SOURCE_NAME}:5]",
    ),
    (
        "Compare two ideas",
        "Compare two related concepts from my materials and cite both.",
        "How do merge sort and quicksort differ?",
        f"**Merge sort** splits the list in half and does its main work when merging the sorted halves. "
        f"It runs in O(n log n) time. [{SOURCE_NAME}:4]\n\n"
        f"**Quicksort** does its main work when partitioning around a pivot. "
        f"It averages O(n log n) and can take O(n²). [{SOURCE_NAME}:5]",
    ),
    (
        "Explain a concept",
        "Explain one key concept from my materials step by step.",
        "How does merge sort work?",
        f"1. Split the list into two halves. [{SOURCE_NAME}:4]\n"
        f"2. Sort each half recursively. [{SOURCE_NAME}:4]\n"
        f"3. Combine the two sorted halves into a single sorted list. [{SOURCE_NAME}:4]",
    ),
    (
        "Quiz me",
        "Write a quick self-test question based on my materials and cite the answer.",
        "Can you quiz me on sorting?",
        "**Question:** What operation does merge sort use after sorting each half?\n\n"
        f"**Answer:** It merges both sorted halves into one sorted list. [{SOURCE_NAME}:4]",
    ),
)

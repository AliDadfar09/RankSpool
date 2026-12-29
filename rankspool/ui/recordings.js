// Four CPU comparisons from the local Qwen3 0.6B run, 29 December 2026.
window.recordings = [
  {
    "prompt": "52 - 3 * (7 + 8)",
    "skill": [
      "-1",
      false
    ],
    "name": "math-core@0.3.0",
    "task": "math",
    "reason": "Recognized arithmetic or a linear equation",
    "exact": "7",
    "base": [
      "52 - 3 * (7 + 8)",
      true
    ]
  },
  {
    "prompt": "Write Python solve(x) for x times 3 plus 5.",
    "skill": [
      "def solve(x): return x * 3 + 5",
      false
    ],
    "name": "python-core@0.1.0",
    "task": "python",
    "reason": "Request to write or repair a numeric function",
    "exact": null,
    "base": [
      "```python\ndef solve(x):\n    return x * 3 + 5\n```",
      false
    ]
  },
  {
    "prompt": "Change my order from 8 mugs to 4. Return item and qty as JSON.",
    "skill": [
      "{\"item\":\"mugs\",\"qty\":4}",
      false
    ],
    "name": "json-core@0.1.0",
    "task": "json",
    "reason": "Item and quantity extraction",
    "exact": null,
    "base": [
      "```json\n{\n  \"item\": \"mug\",\n  \"qty\": 4\n}\n```",
      false
    ]
  },
  {
    "prompt": "احسب ٧ + ٥",
    "skill": [
      "12",
      false
    ],
    "name": "math-core@0.3.0",
    "task": "math",
    "reason": "Recognized arithmetic or a linear equation",
    "exact": "12",
    "base": [
      "12",
      false
    ]
  }
];

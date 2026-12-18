# Reader acceptance cases

Start a change with one representative example, its expected result and
a control that should stay unchanged. Reproduce a bug with a focused
test before fixing it. Verify what a caller actually receives.

| Scenario | Expected outcome |
| --- | --- |
| The original text is ০১২৩ and the other reading is 0123 | Keep the original text and position. The digits have the same values and different scripts. |
| The other reading is ১২৩ | The missing zero changes the identifier. Never compare the strings as integers. |
| A field says ৫০০ and the alternative says ৫৫০ | Show the disagreement against the original evidence. Never silently replace the amount. |
| A crop is refused after earlier crops succeeded | Return no partial text. Preserve the required usage and failure evidence for that caller. |

For the [digit comparison](digits.md), exercise the existing tests
from the project root with the pinned fonts and image environment.

```bash
python3 -B -m unittest discover -s tests -p test_digits.py
```

Choose the tests for the stage you changed. A page or transport change
also needs its corresponding [Gateway checks](gateway-development.md).
For a user interface change use the [review cases](ui-handoff.md).
Preserve the [integration contract](integration.md). Report coverage
and skipped checks. Scripted cases alone cannot qualify a model.

Before a pilot, follow the [roadmap](roadmap.md) for independent pages,
original word positions, numeric errors, per-caller limits and review.
Product approval, the model decision and deployment remain separate.

# <Feature>: technical design

Status: draft | ready to implement. Written against commit `<hash>` on <date>.

Test plan: [<name>-test-plan.md](<name>-test-plan.md).

<!-- Delete sections that do not apply. State each fact once. -->

## 1. Summary

What the user can do afterwards, and what never happens.

**Out of scope:** …

## 2. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| | | User / Design |

## 3. Data

What is stored, sent or removed. For anything private, list what is allowed through and leave the rest out by default.

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/<name>-design.md`.

```python file=app/new_module.py
"""The whole of a new file."""
```

```python file=app/main.py
<<<<<<<
text that occurs exactly once in the file
=======
its replacement
>>>>>>>
```

| Request | Result | Status |
| --- | --- | --- |

**Traps:** what looks right but is not, and why.

## 5. Frontend

Each element and how it behaves; each outcome and the exact message for it. Cover loading, failure, partial failure, and closing halfway.

**Traps:** …

## 6. Tests

Automated cases with expected results. Browser and command-line checks belong in the test plan.

**Verified so far:** what was run, and what was not.

## 7. Existing issues nearby

Already in the code. Do not fix them as part of this feature.

## 8. Definition of done

- Behaviour in place, automated tests and test plan passing, README updated.
- Existing behaviour unchanged. No new dependencies unless listed in section 2.

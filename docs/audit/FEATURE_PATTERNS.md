# Feature Building Patterns — Exam Platform

> Read this before building any new feature. These patterns exist because 
> we learned from the mistakes in the first 15 phases.
> Last updated: 2026-04-06

---

## The Right Way to Build a Backend Feature

### Pattern: Thin API → Service → Model

```
1. Define the Pydantic schemas (request + response) in app/schemas/
2. Write the service function in app/services/
3. Write a thin API endpoint in app/api/ that calls the service
4. Write an Alembic migration if a DB column changed
5. Write unit tests for the service function
6. Write an integration test for the API endpoint
```

**Never** put query-building or business logic in the API endpoint. 
The endpoint's job is: validate → delegate → serialize.

### Example: Adding a new filter to /api/questions

BAD — logic in endpoint:
```python
@router.get("/questions")
def list_questions(board: str = None, db: Session = Depends(get_db)):
    query = db.query(Question)
    if board:
        query = query.filter(Question.exam_board == board.upper())
    # ... 40 more lines of filter logic
```

GOOD — logic in service:
```python
# app/services/search/question_filter.py
def build_question_query(db: Session, params: QuestionFilterParams) -> Query:
    """Build a SQLAlchemy query from filter parameters.
    
    # AUDIT: All filters are AND-ed. OR-logic must be explicit via SQLAlchemy or_().
    # AUDIT: Returns only AdminApproved, non-flagged questions.
    """
    query = db.query(Question).filter(
        Question.review_status == ReviewStatus.ADMIN_APPROVED.value,
        Question.is_flagged_for_review.is_(False),
    )
    if params.board:
        query = query.filter(Question.exam_board == params.board.upper())
    # ...
    return query

# app/api/questions.py
@router.get("/questions")
def list_questions(params: QuestionFilterParams = Depends(), db: Session = Depends(get_db)):
    questions = build_question_query(db, params).offset(...).limit(...).all()
    return [QuestionListItem.model_validate(q) for q in questions]
```

---

## The Right Way to Build a Frontend Feature

### Pattern: Store Action → Optimistic Update → API Call → Error Recovery

```
1. Define the action in the relevant Zustand store
2. Apply optimistic local state update FIRST (instant UI feedback)
3. Call the API
4. On error: revert optimistic update, set error state
5. On success: optionally update with server response if it differs
```

**Never** reload the full parent resource after a single mutation.

```ts
// BAD (current pattern — causes double network calls):
addSection: async (data) => {
  await paperBuilderService.addSection(paperId, data);
  const fresh = await paperBuilderService.getPaper(paperId); // ← REDUNDANT
  set({ currentPaper: fresh });
}

// GOOD (optimistic update):
addSection: async (data) => {
  const { currentPaper } = get();
  // 1. Optimistic update
  const tempSection = { id: -Date.now(), ...data, questions: [] };
  set({ currentPaper: { ...currentPaper, sections: [...currentPaper.sections, tempSection] } });
  
  try {
    // 2. Persist
    const created = await paperBuilderService.addSection(currentPaper.id, data);
    // 3. Replace temp with real (swap temp id with server id)
    set(state => ({
      currentPaper: replaceTempSection(state.currentPaper!, tempSection.id, created)
    }));
  } catch (err) {
    // 4. Revert on failure
    set(state => ({
      currentPaper: { ...state.currentPaper!, sections: state.currentPaper!.sections.filter(s => s.id !== tempSection.id) },
      error: "Failed to add section",
    }));
  }
}
```

### Pattern: Component reads from store, never fetches directly

```tsx
// BAD — component fetches:
function SectionList() {
  const [sections, setSections] = useState([]);
  useEffect(() => { fetchSections().then(setSections); }, []);
}

// GOOD — component reads from store:
function SectionList() {
  const sections = useBuilderStore(s => s.currentPaper?.sections ?? []);
}
```

---

## How to Add a New Celery Task

1. Define the task function in `app/tasks/` (not in services)
2. The task should: load from DB → call service → persist result → log
3. Tasks must handle their own exceptions and log them — don't let tasks crash silently
4. Always test tasks with a mock Celery result (not requiring a real broker)

```python
# AUDIT: Celery tasks are the ONLY place that call service functions that 
# touch both the extraction pipeline AND the database. The pipeline itself 
# is DB-free. Keep this boundary.
@celery_app.task(bind=True, max_retries=3)
def run_extraction_task(self, resource_id: int):
    try:
        with get_db_session() as db:
            resource = db.get(Resource, resource_id)
            # ... call pipeline, persist results
    except Exception as exc:
        logger.error("Extraction task failed for resource %d: %s", resource_id, exc)
        raise self.retry(exc=exc)
```

---

## How to Add a New Database Column

1. Add the column to the SQLAlchemy model in `app/models/`
2. Generate the migration: `alembic revision --autogenerate -m "description"`
3. Review the generated migration — autogenerate is not always correct
4. Add the field to the relevant Pydantic schema in `app/schemas/`
5. Update any service functions that create/update that model

```
# AUDIT: Never add a column to a model without a migration. 
# The CI test suite runs migrations against a fresh DB — missing 
# migrations will be caught there.
```

---

## Error Handling Rules

### Backend

```python
# NEVER do this:
try:
    result = some_operation()
except Exception:
    pass  # ← hides bugs

# MINIMUM acceptable:
except Exception:
    logger.warning("Operation failed", exc_info=True)

# For user-facing failures (API endpoints):
except SomeServiceError as exc:
    raise HTTPException(status_code=400, detail=str(exc))

# For infrastructure failures that should be retried:
except Exception as exc:
    raise self.retry(exc=exc)  # in Celery tasks
```

### Frontend

```ts
// NEVER do this:
try {
  await someApiCall();
} catch {
  // silent
}

// MINIMUM acceptable:
} catch (err) {
  set({ error: err instanceof Error ? err.message : "Operation failed" });
}
```

---

## Audit Comment Conventions

Use these marker comments to make important decisions visible:

```python
# AUDIT: [why this decision was made / what could go wrong]
# INVARIANT: [guarantee that must hold at this point in the code]
# PERF: [performance tradeoff or known bottleneck]
# SECURITY: [security-relevant decision]
# TODO(fix): [something that needs to be fixed, not just improved]
```

Examples:
```python
# AUDIT: Only AdminApproved questions are returned here. 
# If this filter is removed, students see unapproved content.
query = query.filter(Question.review_status == ReviewStatus.ADMIN_APPROVED.value)

# INVARIANT: pdf_bytes is non-empty here — checked at line 195.
result = extract_text_blocks(pdf_bytes)

# PERF: FTS5 ranking is done in SQLite, not Python. 
# Do not pull all results into memory and sort in Python.
fts_ids = search_questions(q, db)
```

---

## What NOT to Build

1. **Don't abstract for hypothetical future needs.** If one endpoint needs a 
   filter, add the filter. Don't build a "generic filter framework."

2. **Don't add fallback logic for things that can't fail.** 
   Internal service calls don't need `try/except` unless they genuinely can raise.

3. **Don't duplicate state.** If something is in the database, don't also 
   keep it in a local file. If something is in the Zustand store, don't also 
   keep it in component state.

4. **Don't create new "phase" migrations.** Add columns to the latest 
   migration or create a clearly named one: `add_grade_field_to_question`.

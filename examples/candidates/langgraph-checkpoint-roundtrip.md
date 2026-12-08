# Check a restored conversation after a message reset

The December 8 Field Brief replay checked two in-memory operations. With
LangGraph 1.2.24 the reset returned only the retained message. Replaying a write
from a null checkpoint returned that same message. The earlier package kept
two extra messages on reset and raised a TypeError on the null checkpoint.
[Recorded replay and package pins](https://github.com/AthenaTheOwl/ai-field-brief/blob/ae9373c9c951a97b03d9dee4bbc2ecdec5b617f3/briefs/2026-W47/replay.md) · [Upstream fix](https://github.com/langchain-ai/langgraph/pull/9735)

Proposed test for a route with a persistent checkpointer. Write synthetic
messages with distinct IDs, reset the history and keep one new message. Close
the writer, reopen the same thread through the installed storage adapter, and
assert that only the retained ID returns. Check a second thread to detect
cross-thread contamination. Record the adapter and package versions with the
observed IDs. The published replay did not exercise persistence. A reviewer
can decide whether this case belongs in a route's regression suite.

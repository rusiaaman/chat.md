"""How Codex thread items become tool calls and tool results in the transcript.

Codex reports an item as soon as the call is dispatched, when the fields that
describe it are often still empty, and reports the fields that describe its
outcome only on completion. These cover both ends of that.
"""

from __future__ import annotations

import json

from openai_codex.generated.v2_all import (
    CommandExecutionThreadItem,
    McpToolCallThreadItem,
    WebSearchThreadItem,
)

from chatmd.providers.codex import CodexSdkClient, _has_input, _tool_input, _tool_result


def web_search(query: str, results: list | None = None) -> WebSearchThreadItem:
    return WebSearchThreadItem(id="ws-1", query=query, results=results, type="webSearch")


def command(status: str = "completed", **kwargs: object) -> CommandExecutionThreadItem:
    return CommandExecutionThreadItem(
        id="cmd-1",
        command="pwd",
        commandActions=[],
        cwd="/tmp",
        status=status,
        type="commandExecution",
        **kwargs,
    )


def test_a_dispatched_web_search_has_no_parameters_yet() -> None:
    assert not _has_input(_tool_input(web_search("")))
    assert _has_input(_tool_input(web_search("roc auc diversity")))


def test_web_search_parameters_are_the_query_alone() -> None:
    item = web_search("roc auc", results=[{"title": "A paper"}])

    assert _tool_input(item) == {"query": "roc auc"}


def test_web_search_results_are_reported_instead_of_a_bare_completion() -> None:
    assert json.loads(_tool_result(web_search("q", results=[{"title": "A paper"}]))) == [
        {"title": "A paper"}
    ]
    # Standalone search keeps its hits out of band; say what was searched for.
    assert _tool_result(web_search("q")) == "Searched: q"


def test_a_command_result_is_its_output_and_falls_back_to_its_exit_code() -> None:
    assert _tool_result(command(aggregatedOutput="hello\n")) == "hello\n"
    assert _tool_result(command(exitCode=0)) == "Exited with code 0, no output"
    assert _tool_result(command(status="failed")) == "Tool execution failed"


def test_command_parameters_leave_out_the_outcome() -> None:
    data = _tool_input(command(aggregatedOutput="hello", exitCode=0, durationMs=12))

    assert data["command"] == "pwd"
    assert not {"aggregatedOutput", "exitCode", "durationMs", "status"} & set(data)


def test_an_mcp_call_is_named_by_its_server_and_keeps_its_arguments() -> None:
    item = McpToolCallThreadItem(
        id="mcp-1",
        server="server_0",
        tool="read",
        arguments={"path": "a.txt"},
        status="completed",
        type="mcpToolCall",
    )

    identity = CodexSdkClient._tool_identity(item, None)

    assert identity == ("server_0.read", False, {"path": "a.txt"})

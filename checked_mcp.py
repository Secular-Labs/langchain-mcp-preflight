"""Check an MCP server with ConnectorCrew.com before a LangChain agent may use its tools."""

import argparse
import asyncio
import re
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient

CHECKER = "https://connectorcrew.com/mcp"
CHECKS = {  # ConnectorCrew tool -> heading of its verdict line
    "check_protocol": "Model Context Protocol",
    "check_security_basics": "Security basics",
}
PASS, WARN, NO_RESULT = "Pass", "Worth fixing", "No result"


class ServerRefused(Exception):
    """The server did not pass, so none of its tools were loaded."""


def read_verdict(report: str, heading: str) -> str:
    # The report quotes the checked server, so a hostile server could add its own "Pass" heading.
    # Exactly one heading must match; anything else counts as no result.
    found = re.findall(rf"^## {re.escape(heading)}: (.+?)\s*$", report, re.MULTILINE)
    return found[0] if len(found) == 1 else NO_RESULT


def is_accepted(verdicts: dict[str, str], strict: bool = False) -> bool:
    allowed = {PASS} if strict else {PASS, WARN}
    return verdicts.keys() == CHECKS.keys() and set(verdicts.values()) <= allowed


def is_read_only(tool) -> bool:
    return (tool.metadata or {}).get("readOnlyHint") is True


async def check_server(url: str) -> tuple[dict[str, str], str]:
    """Return ({check: verdict}, full report). A check that errors counts as no result."""
    client = MultiServerMCPClient({"checker": {"transport": "streamable_http", "url": CHECKER}})
    verdicts, reports = {}, []
    async with client.session("checker") as session:
        results = await asyncio.gather(*(session.call_tool(name, {"url": url}) for name in CHECKS))
    for (name, heading), result in zip(CHECKS.items(), results):
        text = "\n".join(part.text for part in result.content if part.type == "text")
        verdicts[name] = NO_RESULT if result.isError else read_verdict(text, heading)
        reports.append(text)
    return verdicts, "\n\n".join(reports)


async def load_checked_tools(url: str, *, strict: bool = False, read_only: bool = True) -> list:
    """Load a server's tools as LangChain tools, but only after it passes the checks."""
    verdicts, report = await check_server(url)
    if not is_accepted(verdicts, strict):
        raise ServerRefused(f"{url} was refused: {verdicts}\n\n{report}")
    tools = await MultiServerMCPClient({"server": {"transport": "streamable_http", "url": url}}).get_tools()
    return [t for t in tools if is_read_only(t)] if read_only else tools


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="public https address of the MCP server")
    parser.add_argument("question", nargs="?", help="ask an agent that may use the checked tools")
    parser.add_argument("--model", help='a LangChain model name, for example "openai:<model>"')
    parser.add_argument("--strict", action="store_true", help='also refuse "Worth fixing"')
    parser.add_argument("--allow-writes", action="store_true", help="also load tools not marked read-only")
    args = parser.parse_args()
    if args.question and not args.model:
        parser.error("a question needs --model")

    try:
        tools = await load_checked_tools(args.url, strict=args.strict, read_only=not args.allow_writes)
    except ServerRefused as refused:
        print(refused, file=sys.stderr)
        return 1
    print(f"Accepted. {len(tools)} tool(s) loaded: {', '.join(t.name for t in tools) or 'none'}")

    if args.question:
        from langchain.agents import create_agent

        agent = create_agent(args.model, tools)
        answer = await agent.ainvoke({"messages": [{"role": "user", "content": args.question}]})
        print(answer["messages"][-1].text)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

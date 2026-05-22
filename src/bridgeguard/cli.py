"""BridgeGuard CLI — Click + Rich terminal interface."""

from __future__ import annotations

import time
from datetime import datetime

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from bridgeguard.agents.monitor import TransactionMonitor
from bridgeguard.models.schemas import BridgeName, Severity
from bridgeguard.pipeline import Pipeline
from bridgeguard.storage.database import init_db
from bridgeguard.storage.token_tracker import TokenTracker

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="bridgeguard")
def cli():
    """BridgeGuard — Multi-agent cross-chain bridge security monitor."""
    init_db()


@cli.command()
@click.option("--bridge", type=click.Choice([b.value for b in BridgeName]), default="wormhole")
@click.option("--count", "-n", default=20, help="Number of transactions to simulate")
@click.option("--suspicious-rate", default=0.15, help="Rate of suspicious transactions (0-1)")
def monitor(bridge: str, count: int, suspicious_rate: float):
    """Start monitoring bridge transactions (simulation mode)."""
    bridge_enum = BridgeName(bridge)
    pipeline = Pipeline()

    console.print(Panel(
        f"[bold green]BridgeGuard Monitor[/bold green]\n"
        f"Bridge: {bridge_enum.value}\n"
        f"Simulating {count} transactions ({suspicious_rate*100:.0f}% suspicious)",
        title="🛡️ BridgeGuard",
        border_style="green",
    ))

    alerts_generated = 0
    import random

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Processing transactions...", total=count)

        for i in range(count):
            is_suspicious = random.random() < suspicious_rate
            event = TransactionMonitor.generate_sample_event(
                bridge=bridge_enum,
                amount_usd=random.uniform(100, 10000),
                suspicious=is_suspicious,
            )

            result = pipeline.process_event(event)

            if result.alert:
                alerts_generated += 1
                severity_color = {
                    Severity.LOW: "blue",
                    Severity.MEDIUM: "yellow",
                    Severity.HIGH: "red",
                    Severity.CRITICAL: "bold red",
                }.get(result.alert.severity, "white")

                console.print(f"\n  [{severity_color}]⚠️  ALERT[/{severity_color}] "
                            f"[{severity_color}]{result.alert.title}[/{severity_color}]")
                console.print(f"     Score: {result.risk_assessment.score}/100 | "
                            f"Severity: {result.alert.severity.value.upper()}")

            progress.update(task, advance=1)
            time.sleep(0.1)  # Simulate processing time

    # Summary
    stats = pipeline.get_stats()
    console.print()

    table = Table(title="Pipeline Summary", border_style="green")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white", justify="right")

    table.add_row("Total processed", str(stats["total_processed"]))
    table.add_row("Passed monitor (→ detector)", str(stats["passed_monitor"]))
    table.add_row("Passed detector (→ scorer)", str(stats["passed_detector"]))
    table.add_row("Passed scorer (→ reporter)", str(stats["passed_scorer"]))
    table.add_row("Alerts generated", str(stats["alerts_generated"]))
    table.add_row("Filter rate (monitor)", stats["filter_rates"]["monitor"])
    table.add_row("Tokens used today", f"{stats['tokens_today']:,}")

    console.print(table)


@cli.command()
@click.option("--tx-hash", required=True, help="Transaction hash to replay")
@click.option("--bridge", type=click.Choice([b.value for b in BridgeName]), default="wormhole")
def replay(tx_hash: str, bridge: str):
    """Replay a single transaction through the pipeline."""
    bridge_enum = BridgeName(bridge)
    pipeline = Pipeline()

    console.print(f"[cyan]Replaying transaction:[/cyan] {tx_hash}")
    console.print(f"[cyan]Bridge:[/cyan] {bridge_enum.value}")
    console.print()

    # Generate a suspicious event for the given tx hash
    event = TransactionMonitor.generate_sample_event(
        bridge=bridge_enum,
        suspicious=True,
    )
    # Override tx_hash
    event.tx_hash = tx_hash

    result = pipeline.process_event(event)

    console.print(Panel(
        f"[bold]TX:[/bold] {result.tx_id}\n"
        f"[bold]Stopped at:[/bold] {result.stopped_at}\n"
        f"[bold]Tokens used:[/bold] {result.total_tokens_used:,}\n"
        f"[bold]Latency:[/bold] {result.total_latency_ms}ms",
        title="Pipeline Result",
        border_style="cyan",
    ))

    if result.anomaly_report:
        console.print(f"\n[yellow]Anomaly:[/yellow] confidence={result.anomaly_report.confidence:.2f}, "
                     f"tags={[t.value for t in result.anomaly_report.tags]}")
        console.print(f"  Reasoning: {result.anomaly_report.reasoning}")

    if result.risk_assessment:
        color = "red" if result.risk_assessment.score >= 75 else "yellow"
        console.print(f"\n[{color}]Risk Score:[/{color}] {result.risk_assessment.score}/100 "
                     f"({result.risk_assessment.severity.value.upper()})")
        console.print(f"  Action: {result.risk_assessment.recommended_action.value}")
        console.print(f"  Reasoning: {result.risk_assessment.reasoning}")

    if result.alert:
        console.print(f"\n[bold red]Alert:[/bold red] {result.alert.title}")
        console.print(f"  {result.alert.summary}")
        console.print(f"  Routing: {[c.value for c in result.alert.routing]}")


@cli.command()
@click.option("--days", "-d", default=7, help="Number of days to show")
@click.option("--agent", "-a", default=None, help="Filter by agent name")
def tokens(days: int, agent: str | None):
    """Show token usage statistics."""
    tracker = TokenTracker()

    if agent:
        stats = tracker.get_agent_stats(agent, days=days)
        table = Table(title=f"Token Usage — {agent} (last {days} days)", border_style="cyan")
        table.add_column("Date", style="cyan")
        table.add_column("Calls", justify="right")
        table.add_column("Tokens", justify="right", style="green")
        table.add_column("Avg Latency", justify="right")

        for row in stats:
            table.add_row(
                row["date"],
                str(row["calls"]),
                f"{row['total_tokens']:,}",
                f"{row['avg_latency_ms']:.0f}ms",
            )
        console.print(table)
    else:
        summary = tracker.get_daily_summary()
        table = Table(title=f"Token Usage — {summary['date']}", border_style="cyan")
        table.add_column("Agent", style="cyan")
        table.add_column("Model", style="dim")
        table.add_column("Calls", justify="right")
        table.add_column("Prompt", justify="right")
        table.add_column("Completion", justify="right")
        table.add_column("Total", justify="right", style="green")
        table.add_column("Avg Latency", justify="right")
        table.add_column("Errors", justify="right", style="red")

        for row in summary["agents"]:
            table.add_row(
                row["agent"],
                row["model"],
                str(row["calls"]),
                f"{row['total_prompt']:,}",
                f"{row['total_completion']:,}",
                f"{row['total_tokens']:,}",
                f"{row['avg_latency_ms']:.0f}ms",
                str(row["errors"]),
            )

        console.print(table)
        console.print(f"\n[bold]Total tokens today:[/bold] {summary['total_tokens']:,}")
        console.print(f"[bold]Total calls:[/bold] {summary['total_calls']:,}")


@cli.command()
def status():
    """Show system status."""
    tracker = TokenTracker()
    today_tokens = tracker.get_total_tokens_today()

    # Target: 5M tokens/day
    target = 5_000_000
    progress_pct = (today_tokens / target) * 100

    table = Table(title="BridgeGuard Status", border_style="green")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white", justify="right")

    table.add_row("Version", "0.1.0")
    table.add_row("Status", "[green]Running[/green]")
    table.add_row("Tokens today", f"{today_tokens:,}")
    table.add_row("Daily target", f"{target:,}")
    table.add_row("Progress", f"{progress_pct:.1f}%")
    table.add_row("Timestamp", datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))

    console.print(table)


if __name__ == "__main__":
    cli()

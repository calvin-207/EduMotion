from pathlib import Path
import typer
from rich import print
from .pipeline import Pipeline, PipelineError
app = typer.Typer(no_args_is_help=True)
ROOT = Path(__file__).resolve().parents[2]
def get_pipeline():
    return Pipeline(ROOT / "config/pipeline.yaml")
@app.command()
def init_demo():
    source, target = ROOT / "examples/MATH-G4-001", ROOT / "projects/MATH-G4-001"
    target.mkdir(parents=True, exist_ok=True)
    for f in source.iterdir():
        dest = target / f.name
        if f.is_file() and not dest.exists(): dest.write_bytes(f.read_bytes())
    p = get_pipeline(); p.save(target, p.load(target))
    print(f"[green]Demo initialized: {target}[/green]")
@app.command()
def status(project: Path):
    for name, state in get_pipeline().status(project).items(): print(f"{name:16} {state}")
@app.command()
def complete(project: Path, stage: str):
    try: get_pipeline().complete(project, stage)
    except PipelineError as e: raise typer.BadParameter(str(e)) from e
    print(f"[green]Completed {stage}[/green]")
@app.command()
def approve(project: Path, stage: str):
    try: get_pipeline().approve(project, stage)
    except PipelineError as e: raise typer.BadParameter(str(e)) from e
    print(f"[green]Approved {stage}[/green]")
@app.command()
def invalidate(project: Path, stage: str):
    print({"invalidated": get_pipeline().invalidate(project, stage)})
if __name__ == "__main__": app()

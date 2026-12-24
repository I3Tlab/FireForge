from fireforge.api.handlers.file import resolve
from fireforge.data.metrics import compute_metrics, get_data
from fireforge.state import state_manager
from fireforgeserver.generate_cartesian_shepp_logan_dataset import create
from fireforge.api.registry import syscall


@syscall("data.metrics")
@state_manager
def metrics(reference, target):
    return compute_metrics(get_data(resolve('output', reference)), get_data(resolve('output', target)))


@syscall("data.phantom.generate")
@state_manager
def generate_phantom(name="phantom.h5", **options):
    path = resolve('input', name)
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    create(filename=str(path), **options)
    return {"path": str(path)}

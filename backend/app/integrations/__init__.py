from app.integrations.simulated import SimulatedCarrierExecutor, SimulatedWarehouseExecutor

_carrier = SimulatedCarrierExecutor()
_warehouse = SimulatedWarehouseExecutor()


def get_carrier_executor() -> SimulatedCarrierExecutor:
    return _carrier


def get_warehouse_executor() -> SimulatedWarehouseExecutor:
    return _warehouse

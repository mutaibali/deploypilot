EXPECTED = 200
DESCRIPTION = "Queue a deployment and reconcile through four stages (five HTTP requests per iteration)"


def prepare(_app):
    pass


def step(app, i):
    name = f"bench-{i}"
    code, _ = app.request({"action":"deploy","name":name,"gpus":2,"profile":"Virtual machine"})
    if code != 201:
        return code
    for _ in range(4):
        code, _ = app.request({"action":"reconcile","name":name})
        if code != 200:
            return code
    return code

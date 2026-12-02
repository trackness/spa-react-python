def test_the_health_check_follows_the_served_health_endpoint(
    launcher, launcher_env, run_module
):
    launched = launcher()
    port = launched.url.rsplit(":", 1)[1]
    assert (
        run_module(
            "app.healthcheck", launcher_env(PORT=port, HTTP_PROXY="http://127.0.0.1:9")
        ).returncode
        == 0
    )
    launched.stop()
    assert run_module("app.healthcheck", launcher_env(PORT=port)).returncode == 1

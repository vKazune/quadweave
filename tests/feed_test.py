"""Check the update feed the way Blender uses it.

    python tests/feed_test.py dist
    python tests/feed_test.py https://github.com/vKazune/quadweave/releases/latest/download/index.json

Given a folder, serves it on localhost behind a redirect, like the
``releases/latest/download/`` address on GitHub. Given an address, uses it
as it is. Either way the feed is added to Blender as a remote repository
and QuadWeave is installed from it and run.
"""

import functools
import http.server
import os
import sys
import threading

import bpy


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/latest/download/"):
            self.send_response(302)
            self.send_header("Location", "/files/" + self.path.split("/latest/download/", 1)[1])
            self.end_headers()
            return
        if self.path.startswith("/files/"):
            self.path = "/" + self.path.split("/files/", 1)[1].split("?", 1)[0]
            return super().do_GET()
        self.send_error(404)

    def log_message(self, *args):
        pass


def main():
    url = sys.argv[-1]
    if not url.startswith(("http://", "https://")):
        folder = os.path.abspath(url)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=folder))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/latest/download/index.json" % server.server_address[1]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    preferences = bpy.context.preferences
    preferences.system.use_online_access = True
    repos = preferences.extensions.repos
    repo = repos.new(name="QuadWeave", module="quadweave_feed", remote_url=url)
    index = list(repos).index(repo)

    bpy.ops.extensions.repo_sync(repo_index=index)
    bpy.ops.extensions.package_install(repo_index=index, pkg_id="quadweave", enable_on_install=True)

    modules = [addon.module for addon in preferences.addons if addon.module.endswith(".quadweave")]
    assert modules == ["bl_ext.quadweave_feed.quadweave"], modules
    assert hasattr(bpy.types.Scene, "quadweave")
    bpy.ops.mesh.primitive_monkey_add()
    assert bpy.ops.quadweave.remesh("EXEC_DEFAULT") == {"FINISHED"}
    import tomllib
    from importlib import import_module

    folder = os.path.dirname(import_module(modules[0]).__file__)
    with open(os.path.join(folder, "blender_manifest.toml"), "rb") as handle:
        version = tomllib.load(handle)["version"]
    expected = os.environ.get("QUADWEAVE_EXPECT_VERSION")
    assert not expected or version == expected, "feed served %s, expected %s" % (version, expected)
    print("feed ok: installed %s %s from %s with Blender %s" % (modules[0], version, url, bpy.app.version_string))


if __name__ == "__main__":
    main()
    # Blender's Python module can crash while the interpreter shuts down,
    # after everything has passed. Leave before it gets the chance.
    sys.stdout.flush()
    os._exit(0)

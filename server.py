import json
import os
import sqlite3
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, unquote

BASE_DIR = os.path.abspath("./static")  # directory you want to serve from

DB_PATH = os.path.join(os.path.dirname(__file__), "lilact-demo.sqlite3")
SESSION_COOKIE = "lilact_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days

# ---------- DB ----------

def db():
	conn = sqlite3.connect(DB_PATH)
	conn.row_factory = sqlite3.Row
	# Ensure foreign keys etc if you later add them
	conn.execute("PRAGMA foreign_keys = ON;")
	return conn

def init_db():
	conn = db()
	cur = conn.cursor()

	# users
	cur.execute("""
		CREATE TABLE IF NOT EXISTS users (
		  id INTEGER PRIMARY KEY AUTOINCREMENT,
		  username TEXT NOT NULL UNIQUE,
		  password_hash TEXT NOT NULL,
		  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
		  updated_at TEXT
		);
	""")

	# items
	cur.execute("""
		CREATE TABLE IF NOT EXISTS items (
		  id INTEGER PRIMARY KEY AUTOINCREMENT,
		  title TEXT NOT NULL,
		  content TEXT NOT NULL,
		  created_by INTEGER NOT NULL,
		  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
		  FOREIGN KEY(created_by) REFERENCES users(id) ON DELETE CASCADE
		);
	""")

	# sessions (simple local session store)
	cur.execute("""
		CREATE TABLE IF NOT EXISTS sessions (
		  sid TEXT PRIMARY KEY,
		  user_id INTEGER NOT NULL,
		  username TEXT,
		  created_at INTEGER NOT NULL,
		  last_seen INTEGER NOT NULL
		);
	""")


	cur.execute("""INSERT INTO `users` (`id`, `username`, `password_hash`, `created_at`, `updated_at`) VALUES
					(3, 'test-user-1', '25d55ad283aa400af464c76d713c07ad', '2026-07-11 22:27:35', NULL),
					(4, 'test-user-2', '25d55ad283aa400af464c76d713c07ad', '2026-07-11 22:29:46', NULL);
				""")

	cur.execute("""INSERT INTO `items` (`id`, `title`, `content`, `created_by`, `created_at`) VALUES
					(11, 'What JSX Brings to Python Projects', 'JSX lets you write UI structures in a clear, component-based style, which can pair nicely with python-driven backends. In a typical python app, python can handle routing, authentication, and server-side rendering needs (if you choose), while JSX helps keep frontend markup readable and organized. The result is a smoother split of responsibilities: python for data and logic, JSX for expressive UI.', 3, '2026-07-11 22:28:08'),
					(12, 'Better Component Reuse and Maintainability', 'Using JSX encourages building reusable components that you can compose to create complex interfaces without duplicating markup. When integrated into a python workflow (for example, via a Lilact), those components become a maintainable foundation for your UI. That reuse reduces bugs, makes updates faster, and keeps your presentation layer consistent across pages.', 3, '2026-07-11 22:28:37'),
					(13, 'Stronger Developer Experience with Readable Markup', 'JSX feels familiar to anyone who already understands HTML, but it adds the power to embed JavaScript logic directly where UI is defined. This improves readability compared to scattered template code, especially when you need conditional rendering or dynamic lists. In a python context, that means less glue code and fewer places to hunt when you want to change how something looks based on server-provided data.', 3, '2026-07-11 22:29:32'),
					(14, 'Clearer Data-to-UI Mapping with Props', 'JSX makes it straightforward to pass data into UI via props, which fits naturally with python’s job of producing structured data (arrays, JSON, view models). Once your python backend outputs the right data, your JSX components can render it predictably. This leads to a clean “data in, UI out” model that’s easier to test and reason about.', 4, '2026-07-11 22:30:11'),
					(15, 'More Flexible UI Evolution Over Time', 'Starting with JSX helps you progressively enhance your UI because components can grow as requirements change. In a python application, you can keep core pages working while upgrading specific parts of the frontend to more interactive experiences. That incremental approach reduces rewrite risk and helps teams move toward modern UI patterns without disrupting existing python features.', 4, '2026-07-11 22:30:28');
				""")


	conn.commit()
	conn.close()

# ---------- Helpers ----------

def json_response(handler: BaseHTTPRequestHandler, status: int, payload):
	data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
	handler.send_response(status)
	handler.send_header("Content-Type", "application/json; charset=utf-8")
	handler.send_header("Content-Length", str(len(data)))
	handler.end_headers()
	handler.wfile.write(data)


def safe_path_from_url(url_path: str) -> str | None:
	# url_path like "/", "/index.html", "/dir/", "/a/b.txt"
	rel = unquote(url_path.lstrip("/"))

	# default file(s)
	if rel == "":
		rel = "index.html"
	elif rel.endswith("/"):
		rel = rel + "index.html"

	# resolve + prevent path traversal
	abs_path = os.path.abspath(os.path.join(BASE_DIR, rel))
	if abs_path == BASE_DIR or abs_path.startswith(BASE_DIR + os.sep):
		return abs_path
	return None

def send_file_404_or_file(handler, url_path):
	abs_path = safe_path_from_url(url_path)

	if not abs_path or not os.path.isfile(abs_path):
		json_response(handler, 404, {"error": "Not found"})
		return

	# Minimal content-type handling; you can extend this
	content_type = "application/octet-stream"
	if abs_path.endswith(".html"): content_type = "text/html; charset=utf-8"
	elif abs_path.endswith(".json"): content_type = "application/json; charset=utf-8"
	elif abs_path.endswith(".css"): content_type = "text/css; charset=utf-8"
	elif abs_path.endswith(".js"): content_type = "application/javascript; charset=utf-8"
	elif abs_path.endswith(".jsx"): content_type = "text/jsx; charset=utf-8"
	elif abs_path.endswith(".png"): content_type = "image/png"
	elif abs_path.endswith(".jpg") or abs_path.endswith(".jpeg"): content_type = "image/jpeg"
	elif abs_path.endswith(".svg"): content_type = "image/svg+xml; charset=utf-8"

	with open(abs_path, "rb") as f:
		data = f.read()

	handler.send_response(200)
	handler.send_header("Content-Type", content_type)
	handler.send_header("Content-Length", str(len(data)))
	handler.end_headers()
	handler.wfile.write(data)


def read_json_body(handler: BaseHTTPRequestHandler):
	length = handler.headers.get("Content-Length")
	if not length:
		return None
	try:
		length = int(length)
	except ValueError:
		return None

	raw = handler.rfile.read(length) if length > 0 else b""
	try:
		return json.loads(raw.decode("utf-8") if raw else "")
	except Exception:
		return None

def parse_path(handler: BaseHTTPRequestHandler):
	u = urlparse(handler.path)
	return u.path, u.query

def get_query_params(handler: BaseHTTPRequestHandler):
	q = urlparse(handler.path).query
	return parse_qs(q)

def get_session_user(handler: BaseHTTPRequestHandler):
	cookie_header = handler.headers.get("Cookie") or ""
	cookies = {}
	for part in cookie_header.split(";"):
		part = part.strip()
		if "=" in part:
			k, v = part.split("=", 1)
			cookies[k.strip()] = v.strip()

	sid = cookies.get(SESSION_COOKIE)
	if not sid:
		return None

	conn = db()
	cur = conn.cursor()
	cur.execute("SELECT user_id, username, last_seen FROM sessions WHERE sid = ?", (sid,))
	row = cur.fetchone()
	if not row:
		conn.close()
		return None

	now = int(time.time())
	if now - int(row["last_seen"]) > SESSION_TTL_SECONDS:
		cur.execute("DELETE FROM sessions WHERE sid = ?", (sid,))
		conn.commit()
		conn.close()
		return None

	cur.execute("UPDATE sessions SET last_seen = ? WHERE sid = ?", (now, sid))
	conn.commit()
	conn.close()
	return {"id": int(row["user_id"]), "username": row["username"]}

def set_session_user(handler: BaseHTTPRequestHandler, user_id: int, username: str):
	sid = secrets.token_urlsafe(32)
	now = int(time.time())

	conn = db()
	cur = conn.cursor()
	cur.execute(
		"INSERT INTO sessions (sid, user_id, username, created_at, last_seen) VALUES (?, ?, ?, ?, ?)",
		(sid, int(user_id), username, now, now),
	)
	conn.commit()
	conn.close()

	# HttpOnly cookie
	handler.send_header("Set-Cookie", f"{SESSION_COOKIE}={sid}; HttpOnly; Path=/; Max-Age={SESSION_TTL_SECONDS}")

def clear_session(handler: BaseHTTPRequestHandler):
	cookie_header = handler.headers.get("Cookie") or ""
	sid = None
	for part in cookie_header.split(";"):
		part = part.strip()
		if part.startswith(f"{SESSION_COOKIE}="):
			sid = part.split("=", 1)[1].strip()
			break

	if sid:
		conn = db()
		cur = conn.cursor()
		cur.execute("DELETE FROM sessions WHERE sid = ?", (sid,))
		conn.commit()
		conn.close()

	# Expire cookie
	handler.send_header(
		"Set-Cookie",
		f"{SESSION_COOKIE}=; HttpOnly; Path=/; Max-Age=0"
	)

def get_int_query(params, key, default):
	try:
		v = params.get(key, [None])[0]
		if v is None:
			return default
		iv = int(v)
		return max(0, iv)
	except Exception:
		return default

# ---------- HTTP Handler ----------

class RequestHandler(BaseHTTPRequestHandler):
	#protocol_version = "HTTP/1.1"

	def do_GET(self):
		path, _ = parse_path(self)
		if path == "/items":
			self.handle_items_get()
		else:
			send_file_404_or_file(self, path)

	def do_POST(self):
		path, _ = parse_path(self)
		if path == "/users":
			self.handle_users_post()
		elif path == "/items":
			self.handle_items_post()
		else:
			json_response(self, 404, {"error": "Not found"})

	def do_PUT(self):
		path, _ = parse_path(self)
		if path == "/items":
			self.handle_items_put()
		else:
			json_response(self, 404, {"error": "Not found"})

	def do_DELETE(self):
		path, _ = parse_path(self)
		if path == "/items":
			self.handle_items_delete()
		else:
			json_response(self, 404, {"error": "Not found"})

	# ----- USERS  -----

	def handle_users_post(self):
		data = read_json_body(self)
		if not isinstance(data, dict):
			json_response(self, 400, {"error": "Invalid JSON"})
			return

		action = str((data.get("action") or "")).strip()

		if action == "register":
			username = str((data.get("username") or "")).strip()
			password = str((data.get("password") or ""))

			if not username or password == "":
				json_response(self, 400, {"error": "username and password are required"})
				return

			if len(username) < 3:
				json_response(self, 400, {"error": "username must be at least 3 characters"})
				return
			if len(password) < 6:
				json_response(self, 400, {"error": "password must be at least 6 characters"})
				return

			conn = db()
			cur = conn.cursor()
			cur.execute("SELECT id FROM users WHERE username = ? LIMIT 1", (username,))
			if cur.fetchone():
				conn.close()
				json_response(self, 409, {"error": "username already taken"})
				return

			password_hash = __import__("hashlib").md5(password.encode("utf-8")).hexdigest()

			cur.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
			new_user_id = cur.lastrowid
			conn.commit()
			conn.close()

			# Log in immediately 
			# Set cookie + create session row
			# self.send_response(201)
			# self.send_header("Content-Type", "application/json; charset=utf-8")
			# self.send_header("Content-Length", "0")  # will be overwritten by json_response
			# We'll re-emit headers cleanly by building payload and using json_response with manual header setting:
			# Easiest: create cookie first, then call json_response.
			# But BaseHTTPRequestHandler requires send_response() before send_header().
			# We'll do it properly below: re-run send_response + headers via json_response approach is hard,
			# so we handle cookie before calling json_response by sending directly:
			# -> We'll manually write response here instead.

			payload = {"ok": True, "user": {"id": int(new_user_id), "username": username}}
			# Replace headers properly:
			self._respond_with_cookie_json(201, payload, user_id=int(new_user_id), username=username)
			return

		if action == "status":
			sess = get_session_user(self)
			json_response(self, 200, {"ok": True, "user": ({"id": sess["id"], "username": sess["username"]} if sess else None)})
			return

		if action == "login":
			username = str((data.get("username") or "")).strip()
			password = str((data.get("password") or ""))

			if not username or password == "":
				json_response(self, 400, {"error": "username and password are required"})
				return

			conn = db()
			cur = conn.cursor()
			cur.execute("SELECT id, username, password_hash FROM users WHERE username = ? LIMIT 1", (username,))
			row = cur.fetchone()
			conn.close()

			if not row:
				json_response(self, 401, {"error": "Invalid credentials"})
				return

			password_hash = __import__("hashlib").md5(password.encode("utf-8")).hexdigest()
			if password_hash != row["password_hash"]:
				json_response(self, 401, {"error": "Invalid credentials"})
				return

			payload = {"ok": True, "user": {"id": int(row["id"]), "username": row["username"]}}
			self._respond_with_cookie_json(200, payload, user_id=int(row["id"]), username=row["username"])
			return

		if action == "logout":
			self.send_response(200)
			clear_session(self)
			data_bytes = json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8")
			self.send_header("Content-Type", "application/json; charset=utf-8")
			self.send_header("Content-Length", str(len(data_bytes)))
			self.end_headers()
			self.wfile.write(data_bytes)
			return

		if action == "changePassword":
			sess = get_session_user(self)
			if not sess:
				json_response(self, 401, {"error": "Not logged in"})
				return

			old_password = str(data.get("oldPassword") or "")
			new_password = str(data.get("newPassword") or "")

			if old_password == "" or new_password == "":
				json_response(self, 400, {"error": "oldPassword and newPassword are required"})
				return
			if len(new_password) < 8:
				json_response(self, 400, {"error": "newPassword must be at least 8 characters"})
				return

			conn = db()
			cur = conn.cursor()
			cur.execute("SELECT password_hash FROM users WHERE id = ? LIMIT 1", (int(sess["id"]),))
			row = cur.fetchone()
			if not row:
				conn.close()
				json_response(self, 401, {"error": "Not logged in"})
				return

			old_hash = __import__("hashlib").md5(old_password.encode("utf-8")).hexdigest()
			if old_hash != row["password_hash"]:
				conn.close()
				json_response(self, 403, {"error": "Old password is incorrect"})
				return

			new_hash = __import__("hashlib").md5(new_password.encode("utf-8")).hexdigest()
			cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, int(sess["id"])))
			conn.commit()
			conn.close()

			json_response(self, 200, {"ok": True})
			return

		json_response(self, 400, {"error": "Unknown action"})

	def _respond_with_cookie_json(self, status, payload, user_id: int, username: str):
		# Properly send response with Set-Cookie header
		self.send_response(status)
		self.send_header("Content-Type", "application/json; charset=utf-8")
		set_cookie = self._build_cookie_header(user_id, username)
		self.send_header("Set-Cookie", set_cookie)
		data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def _build_cookie_header(self, user_id, username):
		# Create session row + return cookie value
		sid = secrets.token_urlsafe(32)
		now = int(time.time())
		conn = db()
		cur = conn.cursor()
		cur.execute(
			"INSERT INTO sessions (sid, user_id, username, created_at, last_seen) VALUES (?, ?, ?, ?, ?)",
			(sid, int(user_id), username, now, now),
		)
		conn.commit()
		conn.close()
		return f"{SESSION_COOKIE}={sid}; HttpOnly; Path=/; Max-Age={SESSION_TTL_SECONDS}"

	# ----- ITEMS -----

	def _get_items_id_from_query(self):

		params = get_query_params(self)
		vals = params.get("id", [])
		if not vals:
			return 0
		try:
			return max(0, int(vals[0]))
		except Exception:
			return 0

	def handle_items_get(self):
		params = get_query_params(self)
		item_id = self._get_items_id_from_query()

		if item_id == 0:
			offset = get_int_query(params, "offset", 0)
			count = get_int_query(params, "count", 20)
			count = min(count, 50)

			conn = db()
			cur = conn.cursor()
			cur.execute("""
				SELECT
					i.id,
					i.title,
					i.content,
					u.username,
					i.created_by AS owner_id,
					strftime('%Y-%m-%d %H:%M:%S', i.created_at) AS created_at
				FROM items i
				JOIN users u ON u.id = i.created_by
				ORDER BY i.created_at DESC
				LIMIT ? OFFSET ?
			""", (count, offset))
			rows = cur.fetchall()
			conn.close()

			json_response(self, 200, {"items": [dict(r) for r in rows]})
			return

		conn = db()
		cur = conn.cursor()
		cur.execute("""
			SELECT
				i.id,
				i.title,
				i.content,
				u.username,
				i.created_by AS owner_id,
				strftime('%Y-%m-%d %H:%M:%S', i.created_at) AS created_at
			FROM items i
			JOIN users u ON u.id = i.created_by
			WHERE i.id = ?
		""", (item_id,))
		row = cur.fetchone()
		conn.close()

		json_response(self, 200, {"item": (dict(row) if row else None)})

	def handle_items_post(self):
		item_id = self._get_items_id_from_query()
		if item_id != 0:
			json_response(self, 404, {"error": "Not found"})
			return

		sess = get_session_user(self)
		if not sess:
			json_response(self, 401, {"error": "Not logged in"})
			return

		data = read_json_body(self)
		if not isinstance(data, dict):
			json_response(self, 400, {"error": "Invalid JSON"})
			return

		title = str(data.get("title") or "").strip()
		content = str(data.get("content") or "").strip()

		if title == "":
			json_response(self, 400, {"error": "title is required"})
			return
		if content == "":
			json_response(self, 400, {"error": "content is required"})
			return

		conn = db()
		cur = conn.cursor()
		cur.execute(
			"INSERT INTO items (title, content, created_by) VALUES (?, ?, ?)",
			(title, content, int(sess["id"])),
		)
		new_id = cur.lastrowid
		conn.commit()

		cur.execute("""
			SELECT
				i.id,
				i.title,
				i.content,
				u.username,
				i.created_by AS owner_id,
				strftime('%Y-%m-%d %H:%M:%S', i.created_at) AS created_at
			FROM items i
			JOIN users u ON u.id = i.created_by
			WHERE i.id = ?
		""", (new_id,))
		row = cur.fetchone()
		conn.close()

		json_response(self, 200, {"item": dict(row) if row else None})

	def handle_items_put(self):
		item_id = self._get_items_id_from_query()
		if item_id == 0:
			json_response(self, 404, {"error": "Not found"})
			return

		sess = get_session_user(self)
		if not sess:
			json_response(self, 401, {"error": "Not logged in"})
			return

		conn = db()
		cur = conn.cursor()
		cur.execute("SELECT created_by FROM items WHERE id = ? LIMIT 1", (int(item_id),))
		row = cur.fetchone()
		if not row:
			conn.close()
			json_response(self, 404, {"error": "Item not found"})
			return

		if int(row["created_by"]) != int(sess["id"]):
			conn.close()
			json_response(self, 403, {"error": "Forbidden"})
			return

		data = read_json_body(self)
		if not isinstance(data, dict):
			conn.close()
			json_response(self, 400, {"error": "Invalid JSON"})
			return

		title = str(data.get("title") or "").strip()
		content = str(data.get("content") or "").strip()

		if title == "":
			conn.close()
			json_response(self, 400, {"error": "title is required"})
			return
		if content == "":
			conn.close()
			json_response(self, 400, {"error": "content is required"})
			return

		cur.execute("UPDATE items SET title = ?, content = ? WHERE id = ?", (title, content, int(item_id)))

		cur.execute("""
			SELECT
				i.id,
				i.title,
				i.content,
				u.username,
				i.created_by AS owner_id,
				strftime('%Y-%m-%d %H:%M:%S', i.created_at) AS created_at
			FROM items i
			JOIN users u ON u.id = i.created_by
			WHERE i.id = ?
		""", (int(item_id),))
		updated = cur.fetchone()
		conn.commit()
		conn.close()

		json_response(self, 200, {"item": dict(updated) if updated else None})

	def handle_items_delete(self):
		item_id = self._get_items_id_from_query()
		if item_id == 0:
			json_response(self, 404, {"error": "Not found"})
			return

		sess = get_session_user(self)
		if not sess:
			json_response(self, 401, {"error": "Not logged in"})
			return

		conn = db()
		cur = conn.cursor()
		cur.execute("SELECT created_by FROM items WHERE id = ? LIMIT 1", (int(item_id),))
		row = cur.fetchone()
		if not row:
			conn.close()
			json_response(self, 404, {"error": "Item not found"})
			return

		if int(row["created_by"]) != int(sess["id"]):
			conn.close()
			json_response(self, 403, {"error": "Forbidden"})
			return

		cur.execute("DELETE FROM items WHERE id = ?", (int(item_id),))
		conn.commit()
		conn.close()

		json_response(self, 200, {"ok": True})

	def log_message(self, format, *args):
		# Quiet server logs; comment this out if you want logging.
		return

def main():
	init_db()
	port = int(os.environ.get("PORT", "8000"))
	addr = os.environ.get("HOST", "127.0.0.1")
	HTTPServer((addr, port), RequestHandler).serve_forever()

if __name__ == "__main__":
	main()

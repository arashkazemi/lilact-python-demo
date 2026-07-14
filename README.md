# Lilact Python Demo

### Example of implementing a JSX/Redux website with a Python/SQLite data store using the Lilact library

---

If you find Lilact useful, please consider sponsoring. Your support funds ongoing maintenance, 
performance improvements, and new features. [Sponsor me on GitHub](https://github.com/sponsors/arashkazemi)

---

`Lilact` is an extremely lightweight implementation of the React API that is
designed to work in the browser. `Lilact` works in the browser, so it doesn't rely on any JS/node
back-end and can essentially work with any kind of web server. You can find it on its own repo:

[Lilact repo on GitHub](https://github.com/arashkazemi/lilact) 

---

This repo contains a complete example, a simple blog, written in JSX/Python using `Lilact`. 
It demonstrates

- Simple User management (Register/Login/Change Password/Logout)
- Simple posting of blog items by users (Create/Edit/Delete)

And it uses redux for blog item operations. To test it, you should only have standard python installation. 

---

To start the server, just run the `server.py`:

        python server.py

It will serve on localhost:8000 by default.

Then open `http://localhost:8000` from your browser.

Two users are defined in the demo data, namely `test-user-1` and `test-user-2`. 
Password for both is `12345678`. Notice that each user can only edit/delete its own posts.

This repo contains a snapshot of `Lilact` (`lilact.production.min.js`). You can remove it and use
CDN instead in the `index.html`:

        <script src="https://unpkg.com/lilact/dist/lilact.production.min.js"></script>

It doesn't need any other scripts or libraries, `Lilact` contains everything necessary.

The components and JSX files are in the `client` directory.

--------

Copyright (C) 2024-2026 Arash Kazemi <contact.arash.kazemi@gmail.com>. All rights reserved.

Lilact project is subject to the terms of BSD-2-Clause License. See the `LICENSE.TXT` file for more details.

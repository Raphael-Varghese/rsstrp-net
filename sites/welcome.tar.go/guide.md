# RSSTRP Protocol Guide

RSSTRP resolves custom `rsstrp://` URLs directly into raw GitHub files without needing a backend server.

[← Back to Home](rsstrp://welcome.tar.go/index.md)

---

## Address Resolution Rules

When you type an address into the toolbar, the browser checks your active GitHub node (`sites/<site>/`):

| Address Entered | Resolution Order |
| :--- | :--- |
| `rsstrp://welcome.tar.go` | Checks `index.html`, then `index.md` |
| `rsstrp://welcome.tar.go/guide.md` | Fetches the exact file `guide.md` |
| `rsstrp://welcome.tar.go/app.html` | Fetches the exact file `app.html` |
| `rsstrp://welcome.tar.go/notes` | Checks `notes`, then `notes.html`, then `notes.md` |

---

## Creating Multiple Sites on One Node

You can host as many `.tar.go` sites as you want inside a single repository:

```text
your-repo/
└── sites/
    ├── welcome.tar.go/
    │   ├── index.md
    │   ├── guide.md
    │   └── showcase.md
    └── blog.tar.go/
        └── index.md
```

Visit any site by typing `rsstrp://blog.tar.go` in the address bar.

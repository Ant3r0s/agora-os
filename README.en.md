<p align="center"><img src="docs/imagenes/logo.svg" width="112" alt="Ágora OS glass Á logo"></p>
<h1 align="center">Ágora OS</h1>
<p align="center"><b>A stained-glass desktop for Linux, with a city of agents inside.</b><br><a href="README.md">Español</a></p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/imagenes/portada-noche.webp">
  <img src="docs/imagenes/portada-dia.webp" alt="Ágora on two screens: glass mountains on the laptop, the sea and a whale's tail on the monitor">
</picture>

Ágora replaces the KDE Plasma desktop with its own: dock, notifications, search, lock screen and 25 apps, all made of the same glass. Behind it there is a city where every building is a specialist you can hand work to, using Claude, ChatGPT or a local model that never leaves your machine.

**The interface, the code comments and the docs are in Spanish.** There is no translation yet.

## Try it in a window

It installs nothing and cannot see your files. You need Plasma 6 on Wayland.

```bash
git clone https://github.com/Ant3r0s/agora-os
cd agora-os
./instalar.py --revisar   # lists missing packages
./probar.sh
```

`./instalar.py` installs it in your home folder, without root. `./instalar.py --quitar` puts everything back.

## What makes it different

- **Windows melt together.** Bring two close and their frames merge. The drop on the seam lets an AI compare them, or work inside one.
- **The city shows real work.** Balloons are the agents you opened elsewhere; threads link buildings that are collaborating.
- **It dreams at night**, looking for duplicates and contradictions in what it remembers, and asks you in the morning.
- **No accounts, server or telemetry of its own.** Agents ask before sending, deleting or running anything sensitive.
- **It has a safety net.** A version that fails to start rolls back by itself, and if Ágora crashes the KDE desktop comes back.

## Before you install

It was built by one person for one laptop. It has only been tested on Arch-based systems with Plasma 6.8 and AMD graphics; the store and updates need `pacman`. Installation has been rehearsed in empty home folders, not yet on other machines, so try the window first. KWin still handles windows, locking and the admin password.

[MIT licence](LICENSE) · [Third-party work](TERCEROS.md) · [Security](SECURITY.md)

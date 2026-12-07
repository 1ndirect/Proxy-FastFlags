<h3 align="center">
  <img src="assets/diversion.png" width="128" alt="Diversion">
</h3>

<h1 align="center">D I V E R S I O N</h1>

<h6 align="center"><code>/daɪˈvɜːrʒən/</code></h6>

<p align="center">
  <strong>An open-source FastFlag management experience, built around flexibility, customization, and control.</strong>
  <br>
  Browse, edit, manage, and organize FastFlags with real-time updates and proxy-based control.
</p>

<div align="center">

[![Build Status][shield-repo-workflow]][repo-actions]
[![Discord][shield-discord-server]][discord-invite]
[![Patreon][shield-patreon]][patreon-link]

</div>

<p align="center">
  <img src="https://github.com/user-attachments/assets/9e098aa1-7df7-4629-a169-2cbc5bda85d4" width="21%" alt="Diversion interface">
  <img src="https://github.com/user-attachments/assets/dae01e22-d59a-4741-8110-948b791903b2" width="21%" alt="Diversion flag browser">
  <img src="https://github.com/user-attachments/assets/6446ea74-290e-40d8-9281-edcbbc4fad81" width="21%" alt="Diversion presets">
</p>

<br>

<sub>Project is patched. Fix is under active development · Windows is the initial platform</sub>

<div align="center">

## ✧ Latest Release

### [Diversion v3.6.8](https://github.com/solvexel/Diversion/releases/download/v3.6.8/Diversion-3.6.7.zip)

[**Download for Windows**](https://github.com/solvexel/Diversion/releases/download/v3.6.7/Diversion-3.6.7.zip) · [All Releases](https://github.com/solvexel/Diversion/releases)

</div>

---

## ✦ Overview

**Diversion** is a FastFlag management application designed to make browsing, editing, and managing Roblox configuration flags easier.

Originally developed in 2024 under the name *Flag Browser*, Diversion has evolved into a more comprehensive tool with a dedicated interface, preset management, customizable controls, and proxy-based flag modification.

Whether you're experimenting with individual flags or managing complete configurations, Diversion provides the tools to organize your setup in one place.

## ✦ Features

| Feature | Description |
|:--|:--|
| **Flag Browser** | Browse available FastFlags from a centralized interface. |
| **Real-time Editing** | Modify supported static and dynamic flags while the game is running. |
| **Preset System** | Save, load, and organize complete FastFlag configurations. |
| **Instant Search** | Find specific flags with real-time filtering. |
| **Live Refresh** | Refresh flag data directly from its configured source. |
| **Bulk Toggle** | Enable or disable all modified flags at once. |
| **Custom Themes** | Personalize the interface with customizable themes. |
| **Hotkeys** | Assign keyboard shortcuts to flags and presets. |

## ✦ How It Works

Diversion uses **local proxy interception** to manage supported FastFlag configurations.

Unlike traditional injection-based approaches, Diversion does not inject code into the Roblox client. Instead, it uses a local proxy to intercept and manage supported configuration traffic.

Some changes can be applied dynamically, while others require restarting Roblox.

> [!NOTE]
> - Static flags generally require a Roblox restart.
> - Dynamic flag support depends on the specific flag and implementation.
> - Configuration files are generated automatically on first launch.
> - Proxy functionality must be configured and running for proxy-based features.

## ✦ Frequently Asked Questions

<details>
<summary>Is Diversion open source?</summary>

Yes. Diversion is developed as an open-source project. Refer to the repository's license for the applicable terms.

</details>

<details>
<summary>Is Diversion finished?</summary>

No. Diversion is actively being developed. The current version represents an ongoing stage of development, not the final product.

</details>

<details>
<summary>Will Diversion support Linux and macOS?</summary>

Yes. Linux and macOS are planned expansion targets, with development underway. Android is also on the roadmap.

</details>

<details>
<summary>Does Diversion inject into Roblox?</summary>

Diversion uses proxy-based interception rather than traditional client injection. Its functionality depends on the supported configuration and proxy implementation.

</details>

<details>
<summary>Can using Diversion get my account banned?</summary>

No application can guarantee immunity from account moderation. Using configuration modifications carries potential risks, and users should review Roblox's applicable policies.

</details>

<details>
<summary>Do changes require restarting Roblox?</summary>

Some do. Static flags generally require a restart, while supported dynamic flags can be modified during runtime.

</details>


## ✦ Platform Roadmap

Diversion is not intended to remain a Windows-only application.

Expanding to additional operating systems is part of the project's long-term direction.

| Platform | Availability | Status |
|:--|:--|:--|
| Windows | Initial platform | In development |
| Linux | Upcoming | In development |
| macOS | Upcoming | In development |
| Android | Future platform | Planned |

<sub>Platform availability and timelines are subject to change. No release dates have been announced.</sub>

## ✦ Development

Diversion is an actively developed project. Features, interfaces, and internal implementations may change as development progresses.

The project has been independently developed since 2024, originally under the name **Flag Browser**.

It maintains its own codebase, design direction, and development history.

> [!IMPORTANT]
> Diversion is an AI-assisted project. AI tools are incorporated into the development workflow alongside human direction, implementation, and review.

## ✦ Contributing

Contributions, suggestions, and bug reports are welcome.

1. **Fork** the repository.
2. **Create a branch** for your changes.
3. **Make your changes** following the existing project structure and conventions.
4. **Test** your implementation.
5. **Submit a pull request** with a clear description of your changes.

For bug reports, include relevant logs, reproduction steps, and screenshots when possible.

> [!NOTE]
> Not every flag supports dynamic modification. Static flags generally require a Roblox restart. Functionality is subject to ongoing development.

---

## ✦ Developers
### V1
* **@satlybpro**
* **[@genocyder](https://discord.com/users/1451489285525209119)**
* **[@popbob](https://discord.com/users/702054592262701127)**
* **[@herfdiug](https://discordapp.com/users/333168913544380436)**

<div align="center">

<img src="assets/diversion.png" width="64" alt="Diversion">

### D I V E R S I O N

*Built with a purpose*

<br>

[GitHub](https://github.com/solvexel/Diversion) · [Discord](https://discord.gg/6zqNQTSkr) · [Patreon](https://patreon.com/fastflags)

<br>

<sub>© 2026 <a href="https://lumyna.cc">lumyna.cc</a></sub>

</div>

<!-- Badge references -->

[shield-repo-workflow]: https://img.shields.io/github/actions/workflow/status/solvexel/Diversion/.github/workflows/release.yml?branch=master&label=builds
[shield-discord-server]: https://img.shields.io/discord/1241247795470536725?logo=discord&logoColor=white&label=discord&color=4d3dff
[shield-patreon]: https://img.shields.io/badge/patreon-support-orange?logo=patreon&logoColor=white

[repo-actions]: https://github.com/solvexel/Diversion/actions
[discord-invite]: https://discord.gg/6zqNQTSkr
[patreon-link]: https://patreon.com/fastflags

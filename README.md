# Prairie King – Object-Oriented Python Application

**OOP architecture · Event-driven programming · Desktop GUI development**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white) ![Qt](https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white) ![OOP](https://img.shields.io/badge/Design-Object--Oriented-475569) ![Data](https://img.shields.io/badge/Persistence-JSON-64748B)

An academic desktop application developed in Python and PySide6 to explore object-oriented design, event-driven execution, interactive state management and graphical rendering. An arcade-style game inspired by *Journey of the Prairie King* from *Stardew Valley* serves as the practical application domain.

The focus of this portfolio project is the software implementation: modeling independent entities, coordinating their interactions, handling asynchronous GUI events and managing a complete application lifecycle.

<p align="center">
  <img src="preview/main-menu.png" alt="Prairie King application main menu" width="650">
</p>

## Engineering overview

| Concept | Implementation |
|---|---|
| Object modeling | `Player`, `Enemy` and `Bullet` instances represent runtime entities |
| Inheritance | Custom widgets derive from `QWidget`; `MainWindow` derives from `QMainWindow` |
| Polymorphism | Overridden Qt event handlers customize rendering, input and resizing |
| Encapsulation | Object state and related operations are grouped into classes; attributes are mostly public |
| Composition | `MainWindow` owns screens and media objects; `GameWidget` owns entities, a timer and a sound manager |
| Event-driven execution | Qt signals and slots, timer callbacks and keyboard events |
| Algorithms | AABB collision checks, movement vectors, randomized spawning and score sorting |
| Persistence | Difficulty-specific scores stored in a local JSON file |

## Software architecture

The application contains **10 custom classes** in a single Python entry point. Responsibilities are separated at the class level rather than across Python modules.

```mermaid
classDiagram
    direction TB
    QWidget <|-- GameWidget
    QWidget <|-- MainMenu
    QWidget <|-- ModeSelectMenu
    QWidget <|-- DifficultyMenu
    QWidget <|-- OptionsMenu
    QMainWindow <|-- MainWindow
    MainWindow *-- GameWidget
    MainWindow *-- MainMenu
    MainWindow *-- ModeSelectMenu
    MainWindow *-- DifficultyMenu
    MainWindow *-- OptionsMenu
    GameWidget *-- Player
    GameWidget *-- Enemy
    GameWidget *-- Bullet
    GameWidget *-- SoundManager
    GameWidget *-- QTimer
    SoundManager o-- QMediaPlayer
    MainWindow *-- QMediaPlayer
    MainWindow *-- QVideoWidget
```

### Class responsibilities

| Class | Responsibility |
|---|---|
| [`Player`](prairie_king1.py#L85) | Position, movement speed, orientation and health |
| [`Bullet`](prairie_king1.py#L94) | Projectile position, direction, speed and image |
| [`Enemy`](prairie_king1.py#L102) | Enemy type, dimensions, health, speed and shooting cooldown |
| [`SoundManager`](prairie_king1.py#L46) | Sound effects, volume control and playback cleanup |
| [`GameWidget`](prairie_king1.py#L115) | Simulation state, input, collision handling, rendering and progression |
| [`MainMenu`](prairie_king1.py#L739) | Application entry screen and navigation |
| [`ModeSelectMenu`](prairie_king1.py#L620) | Story or endless mode selection |
| [`DifficultyMenu`](prairie_king1.py#L649) | Difficulty selection and game startup |
| [`OptionsMenu`](prairie_king1.py#L685) | Fullscreen and audio settings |
| [`MainWindow`](prairie_king1.py#L766) | Screen lifecycle, game startup, background music and video transitions |

## Object-oriented programming in practice

### 1. Object modeling and encapsulation

Each entity has its own instance state. For example, every `Player` object stores its current position, health and movement parameters. Constructor arguments allow different initial health values to be used for different difficulty settings.

```python
class Player:
    def __init__(self, x, y, hp=10):
        self.x = x; self.y = y
        self.size = 60; self.speed = 5
        self.facing_right = True
        self.health = hp
        self.max_health = hp
```

This excerpt is from the original source. The entity classes are lightweight state holders; most simulation behavior currently belongs to `GameWidget`. The design uses basic encapsulation, not strict private fields or a separate domain layer.

### 2. Inheritance and polymorphism

`GameWidget` inherits Qt widget functionality and customizes the framework's behavior by overriding methods such as `keyPressEvent`, `keyReleaseEvent`, `resizeEvent` and `paintEvent`. The menu widgets also override `paintEvent` to draw their backgrounds.

Qt invokes the appropriate implementation on the active widget. This is a concrete example of framework-level polymorphism through method overriding; the project does not introduce a custom enemy subclass hierarchy.

### 3. Composition and responsibility grouping

`MainWindow` creates and coordinates the game widget, menus and multimedia objects. `GameWidget` creates a player, collections of enemies and projectiles, a `SoundManager` and a `QTimer`.

This arrangement keeps screen navigation separate from the main simulation. Audio effects are delegated to a dedicated object instead of implementing all media operations directly inside the update loop.

## Event-driven execution

The application runs inside the Qt event loop (`QApplication.exec()`). A `QTimer` schedules simulation updates with a nominal interval of **30 ms** (approximately 33 updates per second; actual timing depends on the event loop).

```mermaid
flowchart TD
    A[Qt event loop] --> B[Keyboard and UI events]
    A --> C[QTimer timeout]
    B --> D[Update input state or navigate]
    C --> E[GameWidget.update_game]
    E --> F[Update movement and spawning]
    F --> G[Update projectiles and collisions]
    G --> H[Check progression and game over]
    H --> I[Request widget repaint]
    I --> J[paintEvent using QPainter]
```

A signal-to-method connection in the original implementation:

```python
self.timer = QTimer(self)
self.timer.timeout.connect(self.update_game)
```

The timer is stopped during level transitions and game-over handling. A multimedia playback-state signal resumes the next level after the loading video stops. Button signals trigger navigation or settings changes.

## Algorithms and state management

### Collision detection

`GameWidget.check_collision()` uses axis-aligned bounding box (AABB) comparisons based on the objects' `x`, `y` and `size` attributes. A collision occurs when the two bounds overlap on both axes. The current implementation uses square bounds based on `size`, rather than pixel-perfect or independent width/height collision geometry.

The same routine is used for player, enemy and projectile interactions without requiring them to share a custom base class.

### Movement and object lifecycle

- Keyboard events maintain movement flags; the timer callback updates positions and clamps the player to the playable region.
- Enemies and projectiles are created as runtime objects and maintained in lists.
- Projectiles use direction vectors; red enemies normalize a direction vector toward the player before firing.
- Out-of-bounds projectiles are removed, and collisions update health, score and object collections.

### Application states and configuration

The main window coordinates navigation, gameplay, video transitions and result dialogs. State is stored using attributes and conditional logic, not a formal State design pattern.

| Difficulty | Player HP | Spawn interval (ticks) | Enemy HP bonus | Boss HP bonus |
|---|---:|---:|---:|---:|
| Easy | 20 | 70 | 0 | 0 |
| Normal | 10 | 50 | 0 | 0 |
| Hard | 6 | 50 | 1 | 20 |

The `DIFFICULTY` dictionary provides a common configuration source. In this implementation, hard mode increases health-related difficulty rather than reducing the spawn interval relative to normal mode.

Story mode progresses through four regular levels and a randomized boss encounter. Endless mode uses a randomized regular map, continuously spawns opponents and records scores. The current code keeps endless-mode enemy selection at the initial level; it does not cycle through every level's enemy assets.

### JSON persistence

The `load_all_scores()` and `save_score()` functions read, update and sort results by difficulty. Scores are stored in `highscore.json`, created locally when a result is saved. The result dialog displays up to ten scores per difficulty; the underlying lists are not truncated by the save routine.

## Graphical interface and multimedia

The interface uses Qt widgets, layouts, keyboard events and custom painting. `QPainter` renders entity sprites, health indicators, score indicators and the background. The application also supports fullscreen switching, music and sound-effect volume control, and video transitions between story levels.

The application retains its original Serbian-language interface and academic source code. English-localized interface illustrations are provided for documentation.

## Application screenshots

The menu, settings, highscore and loading images are edited English-language illustrations of the original interface. Gameplay and boss-stage screenshots are unchanged. The illustrations do not represent a separate English-language application build.

| Mode selection | Difficulty configuration |
|---|---|
| ![Mode selection](preview/mode-selection.png) | ![Difficulty menu](preview/difficulty.png) |

| Runtime simulation | Boss encounter |
|---|---|
| ![Gameplay](preview/gameplay.png) | ![Boss stage](preview/boss-stage.png) |

| Settings and audio control | Persistent scores |
|---|---|
| ![Settings](preview/settings.png) | ![Highscores](preview/highscores.png) |

<p align="center">
  <img src="preview/loading-transition.png" alt="Video transition between levels" width="520">
</p>
<p align="center"><em>Multimedia-driven level transition</em></p>

## Technical documentation

- [English project documentation (PDF)](docs/project-documentation-en.pdf)
- [Editable English documentation (Word)](docs/project-documentation-en.docx)

The report covers installation, application screens, controls, all ten classes, event handling, game-state updates, and JSON persistence.

## Repository structure

```text
python-oop-prairie-king/
├── prairie_king1.py    # Application source (10 classes)
├── Slike/              # Images, sprites and loading video
├── Zvuk/               # Music and sound effects
├── Font/               # Original title fonts (optional; Arial fallback)
├── preview/            # Application screenshots
├── docs/               # English technical documentation
├── requirements.txt    # Python dependency
├── .gitignore
└── README.md
```

`highscore.json` is generated locally when scores are saved and is not tracked.

## Running locally

Use Python 3 with a compatible PySide6 release. The original dependency version was not recorded.

1. Clone or download this repository.
2. Keep the `Slike/` and `Zvuk/` resource directories beside `prairie_king1.py`. The original `Font/` folder may be retained for the custom title typeface; the application falls back to Arial if it is absent.
3. Create a virtual environment and install the dependency:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python prairie_king1.py
```

| Input | Action |
|---|---|
| W / A / S / D | Movement (boss stage restricts movement to A / D) |
| Arrow keys | Shoot in the selected direction |
| Escape | Exit the application |

Qt Multimedia playback may depend on platform-specific multimedia support.

## Validation and engineering improvements

The original project was documented with UI screenshots and example usage. Python syntax was checked for this portfolio package; the GUI and multimedia were not executed in the preparation environment. No automated test suite or test pass count is claimed.

Potential next steps for a more maintainable and testable design:

- Extract simulation and collision logic from `GameWidget` into independent Python modules.
- Add unit tests for collision boundaries, difficulty configuration and score persistence.
- Replace square collision bounds with explicit width and height where appropriate.
- Separate rendering from simulation and cache frequently loaded pixmaps.
- Improve state transitions and exception handling; eliminate duplicated methods.

These are proposed improvements, not features already implemented.

## Attribution and scope

**Author:** Aleksandar Nikolić

Academic project for the course *Measurement Information Systems and Smart Technologies*, supervised by Đorđe Novaković, Faculty of Technical Sciences, University of Novi Sad.

The project is an independent educational implementation inspired by the arcade minigame in *Stardew Valley*. It is not an official game release or an affiliated product.

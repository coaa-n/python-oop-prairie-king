import sys
import os
import json
import math
import random
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QMessageBox, QPushButton,
    QVBoxLayout, QHBoxLayout, QLabel, QSlider
)
from PySide6.QtCore import Qt, QTimer, QUrl, QPoint
from PySide6.QtGui import QPainter, QColor, QPixmap, QFont, QFontDatabase, QPolygon, QPen
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

HIGH_SCORE_FILE = "highscore.json"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ZVUK  = os.path.join(BASE_DIR, "Zvuk")  + os.sep
SLIKE = os.path.join(BASE_DIR, "Slike") + os.sep

# tezine
DIFFICULTY = {
    "Lako":   {"player_hp": 20, "spawn_interval": 70, "enemy_hp_bonus": 0, "boss_hp_bonus":  0},
    "Srednje":{"player_hp": 10, "spawn_interval": 50, "enemy_hp_bonus": 0, "boss_hp_bonus":  0},
    "Tesko":  {"player_hp":  6, "spawn_interval": 50, "enemy_hp_bonus": 1, "boss_hp_bonus": 20},
}

# high socore
def load_all_scores():
    try:
        with open(os.path.join(BASE_DIR, HIGH_SCORE_FILE), "r") as f:
            data = json.load(f)
            return data.get("scores_by_difficulty", {"Lako": [], "Srednje": [], "Tesko": []})
    except:
        return {"Lako": [], "Srednje": [], "Tesko": []}

def save_score(score, difficulty):
    all_scores = load_all_scores()
    if difficulty not in all_scores:
        all_scores[difficulty] = []
    all_scores[difficulty].append(score)
    all_scores[difficulty].sort(reverse=True)
    with open(os.path.join(BASE_DIR, HIGH_SCORE_FILE), "w") as f:
        json.dump({"scores_by_difficulty": all_scores}, f)

# zvuk
class SoundManager:
    def __init__(self):
        self.volume = 0.5
        self._players = []

    def play(self, filename):
        player = QMediaPlayer()
        audio_out = QAudioOutput()
        audio_out.setVolume(self.volume)
        player.setAudioOutput(audio_out)
        player.setSource(QUrl.fromLocalFile(ZVUK + filename))
        player.play()
        player.playbackStateChanged.connect(lambda state, p=player, a=audio_out: self._cleanup(state, p, a))
        self._players.append((player, audio_out))

    def _cleanup(self, state, player, audio_out):
        if state == QMediaPlayer.PlaybackState.StoppedState:
            if (player, audio_out) in self._players:
                self._players.remove((player, audio_out))

    def set_volume(self, value):
        self.volume = value / 100.0

    def play_death(self, enemy_type, level):
        t = enemy_type
        if level == 1:
            if t in ('red', 'orange'): self.play("or_cr.mp3")
            elif t in ('purple', 'pink'): self.play("pu_pi.mp3")
        elif level == 2:
            if t in ('red',): self.play("cr1_cr2.mp3")
            elif t in ('purple', 'pink', 'orange'): self.play("pu1_pi1_or1.mp3")
        elif level == 3:
            if t in ('red',): self.play("cr1_cr2.mp3")
            elif t in ('purple', 'pink', 'orange'): self.play("or2_pu2.mp3")
        elif level == 4:
            if t in ('orange', 'purple', 'pink'): self.play("pi3_pu3_or3.mp3")
            elif t in ('red',): self.play("cr3.mp3")

# igrac
class Player:
    def __init__(self, x, y, hp=10):
        self.x = x; self.y = y
        self.size = 60; self.speed = 5
        self.facing_right = True
        self.health = hp
        self.max_health = hp

# meci
class Bullet:
    def __init__(self, x, y, dx, dy, image_file, width, height):
        self.x = x; self.y = y
        self.size = max(width, height)
        self.dx = dx; self.dy = dy; self.speed = 10
        self.image = QPixmap(image_file).scaled(width, height)

# azdaje
class Enemy:
    def __init__(self, x, y, type_, width=60, height=60, hp_bonus=0):
        self.x = x; self.y = y
        self.type = type_
        self.width = width; self.height = height
        self.size = max(width, height)
        base_hp = 3 if 'pu' in type_ else 1
        self.health = base_hp + hp_bonus
        self.speed = 4 if 'or' in type_ else 2
        self.shoot_cooldown = 50
        self.shoot_timer = random.randint(0, self.shoot_cooldown)

# widgeti
class GameWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_game)
        self.setMinimumSize(800, 600)

        self.base_width = 800; self.base_height = 600; self.scale_factor = 1.0
        self.game_started = False
        self.level = 1
        self.player = Player(400, 300)
        self.bullets = []; self.enemy_bullets = []; self.enemies = []
        self.spawn_timer = 0; self.score = 0
        self.player_shoot_cooldown = 20; self.player_shoot_timer = 0
        self.boss_spawned = False

        # game mode i tezina
        self.game_mode = "prica"   
        self.difficulty = "Srednje"
        self.infinite_level = 1    

        self.sound_manager = SoundManager()

        self.player_img_right = QPixmap(SLIKE + "rs.png").scaled(40, 60)
        self.player_img_left  = QPixmap(SLIKE + "rs1.png").scaled(40, 60)

        self.enemy_bullet_imgs = {
            1: SLIKE+"fb.png", 2: SLIKE+"fb1.png",
            3: SLIKE+"fb2.png", 4: SLIKE+"fb3.png"
        }
        self.boss_bullet_imgs = {
            "boss1": SLIKE+"bfb1.png",
            "boss2": SLIKE+"bfb2.png",
            "boss3": SLIKE+"bfb3.png"
        }
        self.enemy_images_per_level = {
            1: {"red":SLIKE+"cr.png",  "orange":SLIKE+"or.png",  "purple":SLIKE+"pu.png",  "pink":SLIKE+"pi.png"},
            2: {"red":SLIKE+"cr1.png", "orange":SLIKE+"or1.png", "purple":SLIKE+"pu1.png", "pink":SLIKE+"pi1.png"},
            3: {"red":SLIKE+"cr2.png", "orange":SLIKE+"or2.png", "purple":SLIKE+"pu2.png", "pink":SLIKE+"pi2.png"},
            4: {"red":SLIKE+"cr3.png", "orange":SLIKE+"or3.png", "purple":SLIKE+"pu3.png", "pink":SLIKE+"pi3.png"},
            5: {"boss1":SLIKE+"boss1.png","boss2":SLIKE+"boss2.png","boss3":SLIKE+"boss3.png"}
        }
        self.enemy_images_flipped = {
            2: {"orange":SLIKE+"or1d.png","purple":SLIKE+"pu1d.png","pink":SLIKE+"pi1d.png"},
            3: {"orange":SLIKE+"or2d.png","purple":SLIKE+"pu2d.png","pink":SLIKE+"pi2d.png"},
        }
        self.enemy_dimensions = {
            1: {"red":(60,60),"orange":(40,60),"purple":(60,60),"pink":(60,60)},
            2: {"red":(60,60),"orange":(60,60),"purple":(60,60),"pink":(60,60)},
            3: {"red":(60,60),"orange":(70,60),"purple":(60,60),"pink":(60,60)},
            4: {"red":(50,70),"orange":(50,60),"purple":(50,50),"pink":(50,50)},
            5: {"boss1":(200,200),"boss2":(200,200),"boss3":(200,200)}
        }
        self.background_imgs = {
            1:SLIKE+"lvl1.png", 2:SLIKE+"lvl2.png",
            3:SLIKE+"lvl3.png", 4:SLIKE+"lvl4.png",
            5.1:SLIKE+"lvl5.1.jpg", 5.2:SLIKE+"lvl5.2.jpg", 5.3:SLIKE+"lvl5.3.jpg"
        }
        self.background_img = QPixmap(self.background_imgs[1])
        self.move_up = self.move_down = self.move_left = self.move_right = False

    def _diff(self):
        return DIFFICULTY[self.difficulty]

    def start_new_game(self, mode="prica", difficulty="Srednje"):
        self.game_mode = mode
        self.difficulty = difficulty
        cfg = self._diff()

        self.level = 1
        self.player = Player(400, 300, cfg["player_hp"])
        self.bullets = []; self.enemy_bullets = []; self.enemies = []
        self.spawn_timer = 0; self.score = 0
        self.player_shoot_timer = 0
        self.move_up = self.move_down = self.move_left = self.move_right = False
        self.boss_spawned = False

        if mode == "beskonacno":
            self.infinite_map = random.choice([1, 2, 3, 4])
            self.background_img = QPixmap(self.background_imgs[self.infinite_map])
        else:
            self.background_img = QPixmap(self.background_imgs[1])

        self.game_started = True
        self.update_scale_factor()
        self.timer.start(30)
        self.update()

    def update_scale_factor(self):
        self.scale_factor = min(self.width() / self.base_width, self.height() / self.base_height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.game_started:
            self.update_scale_factor()

    def keyPressEvent(self, event):
        if not self.game_started:
            return
        if event.key() == Qt.Key_Escape:
            QApplication.quit()
            return
        if self.level >= 5:
            if event.key() == Qt.Key_A:
                self.move_left = True; self.player.facing_right = False
            elif event.key() == Qt.Key_D:
                self.move_right = True; self.player.facing_right = True
        else:
            if event.key() == Qt.Key_W: self.move_up = True
            elif event.key() == Qt.Key_S: self.move_down = True
            elif event.key() == Qt.Key_A:
                self.move_left = True; self.player.facing_right = False
            elif event.key() == Qt.Key_D:
                self.move_right = True; self.player.facing_right = True

        if self.player_shoot_timer <= 0:
            bw = int(15 * self.scale_factor); bh = int(30 * self.scale_factor)
            shot = False
            if event.key() == Qt.Key_Up:
                self.bullets.append(Bullet(self.player.x+(self.player.size*self.scale_factor)//2-bw//2, self.player.y, 0,-1,SLIKE+"noz.png",bw,bh)); shot=True
            elif event.key() == Qt.Key_Down:
                self.bullets.append(Bullet(self.player.x+(self.player.size*self.scale_factor)//2-bw//2, self.player.y+self.player.size*self.scale_factor,0,1,SLIKE+"nozdo.png",bw,bh)); shot=True
            elif event.key() == Qt.Key_Left:
                self.bullets.append(Bullet(self.player.x, self.player.y+(self.player.size*self.scale_factor)//2-bw//2,-1,0,SLIKE+"nozl.png",bh,bw)); shot=True
            elif event.key() == Qt.Key_Right:
                self.bullets.append(Bullet(self.player.x+self.player.size*self.scale_factor, self.player.y+(self.player.size*self.scale_factor)//2-bw//2,1,0,SLIKE+"nozd.png",bh,bw)); shot=True
            if shot:
                self.sound_manager.play("daggersound.mp3")
            self.player_shoot_timer = self.player_shoot_cooldown

    def keyReleaseEvent(self, event):
        if self.level >= 5:
            if event.key() == Qt.Key_A: self.move_left = False
            elif event.key() == Qt.Key_D: self.move_right = False
        else:
            if event.key() == Qt.Key_W: self.move_up = False
            elif event.key() == Qt.Key_S: self.move_down = False
            elif event.key() == Qt.Key_A: self.move_left = False
            elif event.key() == Qt.Key_D: self.move_right = False

    def _spawn_level(self):
        """Koji level koristimo za slike/dimenzije neprijatelja - samo za boss."""
        return self.level

    def update_game(self):
        if not self.game_started:
            return
        if self.player_shoot_timer > 0:
            self.player_shoot_timer -= 1

        cfg = self._diff()

        # kretanje
        if self.level >= 5:
            if self.move_left: self.player.x -= self.player.speed
            if self.move_right: self.player.x += self.player.speed
            self.player.x = max(0, min(self.width()-self.player.size*self.scale_factor, self.player.x))
            self.player.y = self.height() - 150*self.scale_factor
        else:
            if self.move_up: self.player.y -= self.player.speed
            if self.move_down: self.player.y += self.player.speed
            if self.move_left: self.player.x -= self.player.speed
            if self.move_right: self.player.x += self.player.speed
            self.player.x = max(0, min(self.width()-self.player.size*self.scale_factor, self.player.x))
            self.player.y = max(350*self.scale_factor, min(self.height()-self.player.size*self.scale_factor, self.player.y))

        self.spawn_timer += 1

        # spawn neprijatelja
        if self.level < 5:
            if self.spawn_timer % cfg["spawn_interval"] == 0:
                spawn_lvl = self._spawn_level()  # bira se jednom po spawnu
                enemy_types = list(self.enemy_images_per_level[spawn_lvl].keys())
                type_ = random.choice(enemy_types)
                w, h = self.enemy_dimensions[spawn_lvl][type_]
                ws = int(w*self.scale_factor); hs = int(h*self.scale_factor)
                hp_b = cfg["enemy_hp_bonus"]
                if type_ == "red":
                    e = Enemy(random.randint(0,self.width()-ws), -hs, type_, w, h, hp_b)
                    e.scaled_width=ws; e.scaled_height=hs; e.from_right=False
                    e.spawn_lvl = spawn_lvl
                else:
                    side = random.choice(['bottom','left','right'])
                    if side=='bottom':
                        e = Enemy(random.randint(0,self.width()-ws), self.height(), type_, w, h, hp_b)
                    elif side=='left':
                        e = Enemy(-ws, random.randint(int(250*self.scale_factor),self.height()-hs), type_, w, h, hp_b)
                    else:
                        e = Enemy(self.width(), random.randint(int(250*self.scale_factor),self.height()-hs), type_, w, h, hp_b)
                    e.scaled_width=ws; e.scaled_height=hs; e.from_right=(side=='right')
                    e.spawn_lvl = spawn_lvl
                self.enemies.append(e)

        # boss
        if self.level >= 5:
            if not self.boss_spawned:
                boss_options = [("5.1","boss1"),("5.2","boss2"),("5.3","boss3")]
                map_choice, boss_type = random.choice(boss_options)
                self.background_img = QPixmap(self.background_imgs[float(map_choice)])
                self.bullets=[]; self.enemy_bullets=[]; self.enemies=[]
                w,h = self.enemy_dimensions[5][boss_type]
                ws=int(w*self.scale_factor); hs=int(h*self.scale_factor)
                be = Enemy(self.width()//2-ws//2, int(100*self.scale_factor), boss_type, w, h)
                be.health = 20 + cfg["boss_hp_bonus"]
                be.max_health = be.health
                be.speed = int(3*self.scale_factor)
                be.direction = 1; be.shoot_cooldown=0
                be.scaled_width=ws; be.scaled_height=hs; be.from_right=False
                be.spawn_lvl = 5
                self.enemies.append(be); self.boss_spawned=True

            boss = self.enemies[0]
            boss.x += boss.speed*boss.direction
            if boss.x<=0 or boss.x+boss.scaled_width>=self.width():
                boss.direction *= -1
            if self.spawn_timer%20==0:
                bt = self.boss_bullet_imgs[boss.type]
                for _ in range(3):
                    x=random.randint(0,self.width()-int(15*self.scale_factor))
                    self.enemy_bullets.append(Bullet(x,0,0,1,bt,int(15*self.scale_factor),int(30*self.scale_factor)))

        # meci kretanje
        for b in self.bullets:
            b.x+=b.dx*b.speed; b.y+=b.dy*b.speed
        self.bullets=[b for b in self.bullets if 0<=b.x<=self.width() and 0<=b.y<=self.height()]

        # neprijatelji kretanje
        for enemy in self.enemies:
            if self.level < 5:
                if enemy.x<self.player.x: enemy.x+=enemy.speed
                elif enemy.x>self.player.x: enemy.x-=enemy.speed
                if enemy.y<self.player.y: enemy.y+=enemy.speed
                elif enemy.y>self.player.y: enemy.y-=enemy.speed
                if enemy.type=="red":
                    if enemy.shoot_timer<=0:
                        dx=self.player.x+(self.player.size*self.scale_factor)//2-(enemy.x+enemy.scaled_width//2)
                        dy=self.player.y+(self.player.size*self.scale_factor)//2-(enemy.y+enemy.scaled_height//2)
                        dist=(dx**2+dy**2)**0.5
                        if dist>0: dx/=dist; dy/=dist
                        bs=int(15*self.scale_factor)
                        lvl_key = getattr(enemy, 'spawn_lvl', self.level)
                        self.enemy_bullets.append(Bullet(enemy.x+enemy.scaled_width//2-bs//2, enemy.y+enemy.scaled_height//2-bs//2, dx,dy, self.enemy_bullet_imgs[lvl_key], bs, int(30*self.scale_factor)))
                        enemy.shoot_timer=enemy.shoot_cooldown
                    else:
                        enemy.shoot_timer-=1

        for b in self.enemy_bullets:
            b.x+=b.dx*b.speed; b.y+=b.dy*b.speed
        self.enemy_bullets=[b for b in self.enemy_bullets if 0<=b.x<=self.width() and 0<=b.y<=self.height()]

        # collision
        for enemy in self.enemies[:]:
            for bullet in self.bullets[:]:
                if self.check_collision(bullet, enemy):
                    enemy.health-=1; self.bullets.remove(bullet)
                    if enemy.health<=0:
                        self.enemies.remove(enemy)
                        lvl_key = getattr(enemy, 'spawn_lvl', self.level)
                        self.sound_manager.play_death(enemy.type, lvl_key)
                        self.score+=1
                        if self.level>=5 and len(self.enemies)==0:
                            self.boss_defeated()
                    break
            if self.check_collision(enemy, self.player):
                self.player.health-=1; self.enemies.remove(enemy)
                if self.player.health<=0:
                    self.game_over(); return

        for b in self.enemy_bullets[:]:
            if self.check_collision(b, self.player):
                self.player.health-=1; self.enemy_bullets.remove(b)
                if self.player.health<=0:
                    self.game_over(); return

        # level up (samo prica mod)
        if self.game_mode == "prica":
            if self.level==1 and self.score>=10: self.level_completed()
            elif self.level==2 and self.score>=20: self.level_completed()
            elif self.level==3 and self.score>=30: self.level_completed()
            elif self.level==4 and self.score>=40: self.level_completed()

        self.update()

    def check_collision(self, obj1, obj2):
        return (obj1.x < obj2.x+getattr(obj2,'size',0) and
                obj1.x+getattr(obj1,'size',0) > obj2.x and
                obj1.y < obj2.y+getattr(obj2,'size',0) and
                obj1.y+getattr(obj1,'size',0) > obj2.y)

    def boss_defeated(self):
        self.timer.stop()
        self.sound_manager.play("bossdeath.mp3")
        if self.game_mode == "beskonacno":
            save_score(self.score, self.difficulty)
            self.game_over_beskonacno()
            return
        msg = QMessageBox(self)
        msg.setWindowTitle("POBJEDA!")
        msg.setText("Bravo! Boss je poražen!")
        replay_btn = msg.addButton("Igraj ponovo", QMessageBox.AcceptRole)
        exit_btn   = msg.addButton("Izađi",        QMessageBox.RejectRole)
        msg.exec()
        if msg.clickedButton()==replay_btn: self.start_new_game(self.game_mode, self.difficulty)
        else: QApplication.quit()

    def level_completed(self):
        self.timer.stop()
        self.game_started = False
        self.window().play_loading_video(self.level + 1)

    def game_over(self):
        self.timer.stop()
        self.game_started = False
        if self.game_mode == "beskonacno":
            save_score(self.score, self.difficulty)
            self.game_over_beskonacno()
        else:
            msg = QMessageBox(self)
            msg.setWindowTitle("Game Over")
            msg.setText(f"Game Over! Score: {self.score}")
            retry_btn = msg.addButton("Probaj ponovo", QMessageBox.AcceptRole)
            exit_btn  = msg.addButton("Izađi",         QMessageBox.RejectRole)
            msg.exec()
            if msg.clickedButton()==retry_btn: self.start_new_game(self.game_mode, self.difficulty)
            else: QApplication.quit()

    def game_over_beskonacno(self):
        """Game Over ekran za beskonacno mod sa high score listom po tezinama."""
        all_scores = load_all_scores()

        def top_str(diff):
            lst = all_scores.get(diff, [])[:10]
            if not lst:
                return "  (nema skorova)"
            return "\n".join([f"  {i+1}. {s}" for i, s in enumerate(lst)])

        cur = all_scores.get(self.difficulty, [])
        high = cur[0] if cur else 0

        text = (
            f"Težina: {self.difficulty}\n"
            f"Tvoj score: {self.score}   Rekord ({self.difficulty}): {high}\n\n"
            f"─── Lako ───\n{top_str('Lako')}\n\n"
            f"─── Srednje ───\n{top_str('Srednje')}\n\n"
            f"─── Teško ───\n{top_str('Tesko')}"
        )

        msg = QMessageBox(self)
        msg.setWindowTitle("Game Over - Beskonačno")
        msg.setText(text)
        retry_btn = msg.addButton("Igraj ponovo", QMessageBox.AcceptRole)
        menu_btn  = msg.addButton("Glavni meni",  QMessageBox.AcceptRole)
        exit_btn  = msg.addButton("Izađi",         QMessageBox.RejectRole)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == retry_btn:
            self.start_new_game(self.game_mode, self.difficulty)
        elif clicked == menu_btn:
            self.window().show_main_menu()
        else:
            QApplication.quit()

    def paintEvent(self, event):
        painter = QPainter(self)
        scaled_bg = self.background_img.scaled(self.size(), Qt.KeepAspectRatioByExpanding)
        painter.drawPixmap(0, 0, scaled_bg)

        pw=int(40*self.scale_factor); ph=int(60*self.scale_factor)
        if self.player.facing_right:
            painter.drawPixmap(int(self.player.x), int(self.player.y), self.player_img_right.scaled(pw, ph))
        else:
            painter.drawPixmap(int(self.player.x), int(self.player.y), self.player_img_left.scaled(pw, ph))

        for b in self.bullets: painter.drawPixmap(int(b.x), int(b.y), b.image)
        for b in self.enemy_bullets: painter.drawPixmap(int(b.x), int(b.y), b.image)

        for enemy in self.enemies:
            e_lvl = getattr(enemy, 'spawn_lvl', self.level)
            use_flipped = getattr(enemy, 'from_right', False)
            flipped = self.enemy_images_flipped.get(e_lvl, {})
            if use_flipped and enemy.type in flipped:
                img_file = flipped[enemy.type]
            else:
                img_file = self.enemy_images_per_level.get(e_lvl, {}).get(enemy.type, SLIKE+"cr.png")
            painter.drawPixmap(int(enemy.x), int(enemy.y),
                               QPixmap(img_file).scaled(enemy.scaled_width, enemy.scaled_height))

            #  boss health bar 
            if self.level >= 5:
                max_hp = getattr(enemy, 'max_health', 20)
                bw = int(enemy.scaled_width * 1.2)
                bh = int(16*self.scale_factor)
                bx = int(enemy.x + enemy.scaled_width//2 - bw//2)
                by = int(enemy.y - bh - int(10*self.scale_factor))
                ratio = max(0, enemy.health/max_hp)
                fw = int(bw*ratio)

                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(0,0,0,120))
                painter.drawRoundedRect(bx+3, by+3, bw, bh, 4, 4)
                painter.setBrush(QColor(40,0,0))
                painter.setPen(QColor(80,0,0))
                painter.drawRoundedRect(bx, by, bw, bh, 4, 4)

                if fw > 0:
                    for i in range(fw):
                        r_ratio = i/bw
                        painter.setPen(QColor(int(180+75*(1-r_ratio)), int(10*(1-r_ratio)), 0))
                        painter.drawLine(bx+i, by+2, bx+i, by+bh-2)

                pen = QPen(QColor(180,130,20)); pen.setWidth(2)
                painter.setPen(pen); painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(bx, by, bw, bh, 4, 4)

                ds = int(7*self.scale_factor)
                for ddx in [bx-ds//2, bx+bw-ds//2]:
                    cy = by+bh//2
                    pts = [(ddx+ds//2,cy-ds//2),(ddx+ds,cy),(ddx+ds//2,cy+ds//2),(ddx,cy)]
                    painter.setBrush(QColor(200,150,30)); painter.setPen(QColor(120,80,10))
                    painter.drawPolygon(QPolygon([QPoint(p[0],p[1]) for p in pts]))

                painter.setPen(QColor(180,130,20,160))
                for i in range(1,6):
                    rx=bx+int(bw*i/6)
                    painter.drawLine(rx,by+2,rx,by+bh-2)

                painter.setPen(QColor(255,220,100))
                hf=painter.font(); hf.setPointSize(max(7,int(8*self.scale_factor))); hf.setBold(True)
                painter.setFont(hf)
                painter.drawText(bx,by,bw,bh,Qt.AlignCenter,f"{enemy.health}/{max_hp}")

        #  kružni health bar igrača 
        cx=int(50*self.scale_factor); cy=int(50*self.scale_factor)
        radius=int(30*self.scale_factor); thickness=int(7*self.scale_factor)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0,0,0,100))
        painter.drawEllipse(cx-radius+3,cy-radius+3,radius*2,radius*2)
        painter.setBrush(QColor(40,0,0))
        painter.drawEllipse(cx-radius,cy-radius,radius*2,radius*2)

        health_ratio = max(0, self.player.health/self.player.max_health)
        span = int(360*health_ratio*16)
        arc_pen=QPen(QColor(200,20,20)); arc_pen.setWidth(thickness); arc_pen.setCapStyle(Qt.RoundCap)
        painter.setPen(arc_pen); painter.setBrush(Qt.NoBrush)
        r2=radius-thickness//2
        painter.drawArc(cx-r2,cy-r2,r2*2,r2*2,90*16,span)

        gold_pen=QPen(QColor(180,130,20)); gold_pen.setWidth(2)
        painter.setPen(gold_pen); painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(cx-radius,cy-radius,radius*2,radius*2)
        ir=radius-thickness
        painter.drawEllipse(cx-ir,cy-ir,ir*2,ir*2)

        dr=int(3*self.scale_factor)
        for i in range(8):
            ang=math.radians(i*45)
            ddx=int(cx+radius*math.cos(ang)); ddy=int(cy-radius*math.sin(ang))
            painter.setBrush(QColor(200,150,30)); painter.setPen(QColor(120,80,10))
            painter.drawEllipse(ddx-dr,ddy-dr,dr*2,dr*2)

        painter.setPen(QColor(255,220,100))
        hf2=painter.font(); hf2.setPointSize(max(8,int(9*self.scale_factor))); hf2.setBold(True)
        painter.setFont(hf2)
        painter.drawText(cx-radius,cy-radius,radius*2,radius*2,Qt.AlignCenter,str(self.player.health))

        # score prikaz (samo u beskonačnom modu) 
        if self.game_mode == "beskonacno":
            scx = self.width() - int(50*self.scale_factor)
            scy = int(50*self.scale_factor)

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0,0,0,100))
            painter.drawEllipse(scx-radius+3, scy-radius+3, radius*2, radius*2)
            painter.setBrush(QColor(0, 20, 60))
            painter.drawEllipse(scx-radius, scy-radius, radius*2, radius*2)

            # zlatni arc 
            arc_pen2 = QPen(QColor(180, 130, 20)); arc_pen2.setWidth(thickness); arc_pen2.setCapStyle(Qt.RoundCap)
            painter.setPen(arc_pen2); painter.setBrush(Qt.NoBrush)
            painter.drawArc(scx-r2, scy-r2, r2*2, r2*2, 0, 360*16)

            # zlatni border vanjski i unutarnji
            painter.setPen(gold_pen); painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(scx-radius, scy-radius, radius*2, radius*2)
            painter.drawEllipse(scx-ir, scy-ir, ir*2, ir*2)

            # ukrasi - tačkice
            for i in range(8):
                ang = math.radians(i*45)
                ddx = int(scx + radius*math.cos(ang)); ddy = int(scy - radius*math.sin(ang))
                painter.setBrush(QColor(200,150,30)); painter.setPen(QColor(120,80,10))
                painter.drawEllipse(ddx-dr, ddy-dr, dr*2, dr*2)

            # score broj u sredini
            painter.setPen(QColor(255,220,100))
            sf = painter.font()
            score_str = str(self.score)
            fs = max(5, int(9*self.scale_factor)) if len(score_str) <= 3 else max(5, int(7*self.scale_factor))
            sf.setPointSize(fs); sf.setBold(True)
            painter.setFont(sf)
            painter.drawText(scx-radius, scy-radius, radius*2, radius*2, Qt.AlignCenter, score_str)

#  MODE SELECT meni
class ModeSelectMenu(QWidget):
    """Prica | Beskonacno"""
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.background_img = QPixmap(SLIKE+"menu.png")
        layout = QVBoxLayout(); layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Odaberi mod"); title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:28px;color:white;"); layout.addWidget(title)

        for label, mode in [("Priča", "prica"), ("Beskonačno", "beskonacno")]:
            btn = QPushButton(label); btn.setFixedSize(200,50)
            btn.clicked.connect(lambda _, m=mode: self.main_window.show_difficulty(m))
            row = QHBoxLayout(); row.setAlignment(Qt.AlignCenter); row.addWidget(btn)
            layout.addLayout(row)

        back_btn = QPushButton("Nazad"); back_btn.setFixedSize(200,50)
        back_btn.clicked.connect(self.main_window.show_main_menu)
        back_row = QHBoxLayout(); back_row.setAlignment(Qt.AlignCenter); back_row.addWidget(back_btn)
        layout.addLayout(back_row)

        self.setLayout(layout)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0,0,self.background_img.scaled(self.size(),Qt.KeepAspectRatioByExpanding))

# Tezina meni
class DifficultyMenu(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.current_mode = "prica"
        self.background_img = QPixmap(SLIKE+"menu.png")
        layout = QVBoxLayout(); layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Odaberi težinu"); title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:28px;color:white;"); layout.addWidget(title)

        self.desc_labels = {}
        descs = {
            "Lako":   "20 HP • sporiji spawn",
            "Srednje":"10 HP • normalan spawn",
            "Tesko":  " 6 HP • neprijatelji +1 HP • boss +20 HP",
        }
        for diff in ["Lako","Srednje","Tesko"]:
            btn = QPushButton(diff); btn.setFixedSize(200,50)
            btn.clicked.connect(lambda _, d=diff: self.main_window.start_game(self.current_mode, d))
            row = QHBoxLayout(); row.setAlignment(Qt.AlignCenter); row.addWidget(btn)
            layout.addLayout(row)
            lbl = QLabel(descs[diff]); lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("font-size:12px;color:#ccc;"); layout.addWidget(lbl)

        back_btn = QPushButton("Nazad"); back_btn.setFixedSize(200,50)
        back_btn.clicked.connect(self.main_window.show_mode_select)
        back_row = QHBoxLayout(); back_row.setAlignment(Qt.AlignCenter); back_row.addWidget(back_btn)
        layout.addLayout(back_row)
        self.setLayout(layout)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0,0,self.background_img.scaled(self.size(),Qt.KeepAspectRatioByExpanding))

# Opcije meni
class OptionsMenu(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.background_img = QPixmap(SLIKE+"menu.png")
        layout = QVBoxLayout(); layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Opcije"); title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:32px;color:white;"); layout.addWidget(title)

        self.fullscreen_btn = QPushButton("Fullscreen: OFF"); self.fullscreen_btn.setFixedSize(200,50)
        self.fullscreen_btn.clicked.connect(self.toggle_fullscreen)
        fs_row = QHBoxLayout(); fs_row.setAlignment(Qt.AlignCenter); fs_row.addWidget(self.fullscreen_btn)
        layout.addLayout(fs_row)

        vol_lbl = QLabel("Jačina muzike"); vol_lbl.setAlignment(Qt.AlignCenter)
        vol_lbl.setStyleSheet("font-size:16px;color:white;"); layout.addWidget(vol_lbl)

        vol_row = QHBoxLayout(); vol_row.setAlignment(Qt.AlignCenter)
        btn_m = QPushButton("-"); btn_m.setFixedSize(40,40); btn_m.clicked.connect(self.dec_vol)
        self.volume_slider = QSlider(Qt.Horizontal); self.volume_slider.setMinimum(0)
        self.volume_slider.setMaximum(100); self.volume_slider.setValue(50); self.volume_slider.setFixedWidth(160)
        self.volume_slider.setStyleSheet("QSlider::handle:horizontal{background:white;width:16px;}")
        self.volume_slider.valueChanged.connect(lambda v: self.main_window.set_volume(v))
        btn_p = QPushButton("+"); btn_p.setFixedSize(40,40); btn_p.clicked.connect(self.inc_vol)
        vol_row.addWidget(btn_m); vol_row.addWidget(self.volume_slider); vol_row.addWidget(btn_p)
        layout.addLayout(vol_row)

        back_btn = QPushButton("Nazad"); back_btn.setFixedSize(200,50)
        back_btn.clicked.connect(self.main_window.show_main_menu)
        back_row = QHBoxLayout(); back_row.setAlignment(Qt.AlignCenter); back_row.addWidget(back_btn)
        layout.addLayout(back_row)
        self.setLayout(layout)

    def showEvent(self, e):
        super().showEvent(e); self.update_button_text()
        self.volume_slider.setValue(self.main_window.get_volume())

    def toggle_fullscreen(self):
        if self.main_window.isFullScreen(): self.main_window.showNormal()
        else: self.main_window.showFullScreen()
        self.update_button_text()

    def update_button_text(self):
        self.fullscreen_btn.setText("Fullscreen: ON" if self.main_window.isFullScreen() else "Fullscreen: OFF")

    def dec_vol(self): self.volume_slider.setValue(max(0,self.volume_slider.value()-10))
    def inc_vol(self): self.volume_slider.setValue(min(100,self.volume_slider.value()+10))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0,0,self.background_img.scaled(self.size(),Qt.KeepAspectRatioByExpanding))

# MAIN MENU 
class MainMenu(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.background_img = QPixmap(SLIKE+"menu.png")
        layout = QVBoxLayout(); layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Prairie King"); title.setAlignment(Qt.AlignCenter)
        font_id = QFontDatabase.addApplicationFont(os.path.join(BASE_DIR,"Font","Brotheric1.otf"))
        families = QFontDatabase.applicationFontFamilies(font_id)
        title.setFont(QFont(families[0] if families else "Arial", 64))
        title.setStyleSheet("color:white;"); layout.addWidget(title)

        for label, slot in [("Igraj", main_window.show_mode_select),
                             ("Opcije", main_window.show_options),
                             ("Izađi", QApplication.quit)]:
            btn = QPushButton(label); btn.setFixedSize(200,50); btn.clicked.connect(slot)
            row = QHBoxLayout(); row.setAlignment(Qt.AlignCenter); row.addWidget(btn)
            layout.addLayout(row)

        self.setLayout(layout)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0,0,self.background_img.scaled(self.size(),Qt.KeepAspectRatioByExpanding))

# Glavni prozor
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Prairie King"); self.setGeometry(100,100,800,600)
        self.container = QWidget(); self.setCentralWidget(self.container)

        self.audio_output = QAudioOutput(); self.audio_output.setVolume(0.5)
        self.music_player = QMediaPlayer(); self.music_player.setAudioOutput(self.audio_output)
        self.music_player.mediaStatusChanged.connect(self.on_music_loop)
        self.current_music = None

        self.game_widget     = GameWidget()
        self.main_menu       = MainMenu(self)
        self.mode_menu       = ModeSelectMenu(self)
        self.difficulty_menu = DifficultyMenu(self)
        self.options_menu    = OptionsMenu(self)

        self.video_widget = QVideoWidget(self.container)
        self.video_player = QMediaPlayer(); self.video_audio = QAudioOutput()
        self.video_player.setAudioOutput(self.video_audio)
        self.video_player.setVideoOutput(self.video_widget)
        self.video_player.playbackStateChanged.connect(self.on_video_finished)
        self.video_next_level = 2; self.video_widget.hide()

        for w in [self.game_widget, self.main_menu, self.mode_menu,
                  self.difficulty_menu, self.options_menu, self.video_widget]:
            w.setParent(self.container)

        self._hide_all()
        self.main_menu.show()
        self.play_music("intromuzika.mp3")
        self.resizeEvent(None)

    def _hide_all(self):
        for w in [self.game_widget, self.main_menu, self.mode_menu,
                  self.difficulty_menu, self.options_menu, self.video_widget]:
            w.hide()

    def resizeEvent(self, event):
        if hasattr(self,'container'):
            s = self.container.size()
            for w in [self.game_widget, self.main_menu, self.mode_menu,
                      self.difficulty_menu, self.options_menu, self.video_widget]:
                w.setGeometry(0,0,s.width(),s.height())

    def play_music(self, filename):
        if self.current_music==filename: return
        self.current_music=filename
        self.music_player.setSource(QUrl.fromLocalFile(ZVUK+filename))
        self.music_player.play()

    def on_music_loop(self, status):
        if status==QMediaPlayer.MediaStatus.EndOfMedia:
            self.music_player.setPosition(0); self.music_player.play()

    def get_volume(self): return int(self.audio_output.volume()*100)
    def set_volume(self, v):
        self.audio_output.setVolume(v/100.0)
        self.game_widget.sound_manager.set_volume(v)

    def show_main_menu(self):
        self._hide_all(); self.main_menu.show()
        self.play_music("intromuzika.mp3")

    def show_mode_select(self):
        self._hide_all(); self.mode_menu.show()

    def show_difficulty(self, mode):
        self.difficulty_menu.current_mode = mode
        self._hide_all(); self.difficulty_menu.show()

    def show_mode_select(self):
        self._hide_all(); self.mode_menu.show()

    def show_options(self):
        self._hide_all(); self.options_menu.show()

    def start_game(self, mode, difficulty):
        self._hide_all(); self.game_widget.show()
        self.game_widget.start_new_game(mode, difficulty)
        self.play_music("levelimuzika.mp3")

    def play_loading_video(self, next_level):
        self.video_next_level = next_level
        self._hide_all(); self.video_widget.show(); self.video_widget.raise_()
        self.video_player.setSource(QUrl.fromLocalFile(SLIKE+"loading.mp4"))
        self.video_audio.setVolume(self.audio_output.volume())
        self.video_player.play()

    def on_video_finished(self, state):
        if state==QMediaPlayer.PlaybackState.StoppedState:
            self.video_widget.hide(); self.game_widget.show()
            gw=self.game_widget
            gw.level=self.video_next_level
            gw.background_img=QPixmap(gw.background_imgs.get(gw.level, SLIKE+"lvl4.png"))
            gw.bullets=[]; gw.enemy_bullets=[]; gw.enemies=[]
            gw.spawn_timer=0
            gw.move_up=gw.move_down=gw.move_left=gw.move_right=False
            gw.boss_spawned=False; gw.game_started=True
            gw.update_scale_factor(); gw.timer.start(30); gw.setFocus()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

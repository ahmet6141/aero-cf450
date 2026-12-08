# AERO-CF450 v2 Pro Aerospace — Karbon Fiber Filament 3D Baskı Döner Kanat Platformu

**AERO-CF450 (v2 Pro Aerospace Edition)**, 3D yazıcıda karbon fiber katkılı filamentlerle (**PETG-CF, ASA-CF veya PA-CF**) destek gerektirmeden basılmak üzere Blender 4.5 üzerinde profesyonel hard-surface araçları (`apply_stack` non-destructive bevel/weighted normal, prosedürel 3K Twill & Forged Carbon PBR materyaller, `TX_Curvature` yüzey detayları ve **DECALmachine Aircraft** şablonları) kullanılarak oluşturulmuş **450 mm aks açıklıklı (10" pervane sınıfı)** modüler bir quadcopter platformudur.

Tüm 8 parça destek gerektirmeyen (veya minimum köprülemeli) düz baskı yöneliminde hazırlanmıştır ve **220 × 220 mm** standart bir 3D yazıcı tablasına rahatça sığar.

![AERO-CF450 v2 Pro Aerospace](renders/hero_assembled.png)

| Patlatılmış Montaj (Exploded View) | İç Yuvalar & Alt Sensör / LiPo Bay |
| :---: | :---: |
| ![Exploded View](renders/exploded_view.png) | ![Interior and Underside](renders/bottom_and_interior.png) |

![220x220 mm Print Bed Layout](renders/print_bed_layout.png)

---

## 1. Genel Teknik Özellikler

| Parametre | Değer |
| :--- | :--- |
| **Çapraz Aks Mesafesi (Wheelbase)** | **450.0 mm** (Motor merkezleri: `±159.1 mm, ±159.1 mm` @ 45° X) |
| **Maksimum Pervane Sınıfı** | **10" (Ø254 mm)** — komşu pervaneler arası `64.2 mm` açıklık |
| **Tahmini Gövde Ağırlığı (PETG-CF)** | **493.3 g** *(3–4 duvar + %25 Gyroid, ~%58 efektif doluluk)* |
| **Tahmini Gövde Ağırlığı (PA-CF)** | **~451.4 g** *(PA-CF ~1.18 g/cm³ yoğunluk)* |
| **İniş Takımı İz Genişliği & Devrilme Marjı** | **192 mm** merkez-merkez (`210 mm` dış), **78 mm** yükseklik → **~51° yanal (roll) / ~45–52° ileri-geri (pitch)** devrilme direnci |
| **Batarya Yuvası (LiPo Koridoru)** | **141 × 51 × 78 mm** — **4S 3300–5200 mAh / 6S 3000–4500 mAh LiPo** uyumlu (alt gergi kirişinin `24 mm` üzerinde korumalı) |
| **Tahmini Uçuş Süresi (4S 4500–5200 mAh LiPo)** | **15–22 dakika** *(~1.2–1.35 kg AUW, ~%30–35 hover gazı)* |
| **İniş Takımı Yerden Yüksekliği** | **78.0 mm** *(4 noktalı sallanma önleyici taban, 25° kalkık kayak uçları ve alt gergi kirişi)* |
| **Minimum Baskı Tablası İhtiyacı** | **220 × 220 mm** *(en büyük parça XY: `130.5 × 191.5 mm`)* |
| **Motor Bağlantı Uyumu** | Dual **16×16 mm** ve **19×19 mm** M3 slot (2212, 2216, 2810, 3110) |
| **Ana Uçuş Kontrolcüsü Uyumu** | **30.5×30.5 mm (M3)** ve **20×20 mm (M2)** çift delik deseni |

---

## 2. Basılabilir STL Parça Listesi (Ölçülmüş Değerler)

| STL Dosyası | Adet | Üçgen | Boyut X×Y×Z (mm) | Hacim (cm³) | PETG-CF (g) | PA-CF (g) | Baskı Yönelimi |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| [01_lower_chassis.stl](cad/stl/01_lower_chassis.stl) | 1 | 7530 | 130.0 × 189.5 × 26.0 | 174.52 | 130.6 | ~119.5 | Düz alt yüzü tablada (`z=0`) |
| [02_upper_deck.stl](cad/stl/02_upper_deck.stl) | 1 | 3668 | 105.4 × 185.4 × 16.0 | 59.04 | 44.2 | ~40.4 | Düz tabanı tablada (`z=0`) |
| [03_aero_canopy.stl](cad/stl/03_aero_canopy.stl) | 1 | 2488 | 87.0 × 128.0 × 35.0 | 33.12 | 24.8 | ~22.7 | Açık taban kenarı tablada (`z=0`) |
| [04_cf_truss_arm_x4.stl](cad/stl/04_cf_truss_arm_x4.stl) | 4 | 1362 | 186.0 × 38.0 × 19.0 | 55.77 | 41.7 × 4 | ~38.1 × 4 | Alt yüzü yatay tablada (`z=0`) |
| [05a_landing_arch_x2.stl](cad/stl/05a_landing_arch_x2.stl) | 2 | 1108 | 204.0 × 74.5 × 12.0 | 35.13 | 26.3 × 2 | ~24.1 × 2 | Düz yüzü yatay tablada (`z=0`) |
| [05b_skid_runner_x2.stl](cad/stl/05b_skid_runner_x2.stl) | 2 | 464 | 18.0 × 198.0 × 14.0 | 40.10 | 30.0 × 2 | ~27.4 × 2 | Dik tabanı tablada (`z=0`) |
| [06_gps_mast.stl](cad/stl/06_gps_mast.stl) | 1 | 518 | 29.0 × 29.0 × 66.5 | 11.36 | 8.5 | ~7.8 | Taban flanşı tablada dik (`z=0`) |
| [07_nose_camera_pod.stl](cad/stl/07_nose_camera_pod.stl) | 1 | 420 | 44.0 × 22.0 × 28.5 | 7.75 | 5.8 | ~5.3 | Arka montaj flanşı tablada (`z=0`) |
| **TOPLAM** | **13** | — | — | **613.79** | **493.3 g** | **~451.4 g** | **3 adet 220×220 mm tabla** |

> Tüm STL dosyaları `verify_stls.py` ve Blender `qa_check.py --profile print` ile test edilmiş olup %100 watertight (0 açık kenar, 0 non-manifold kenar, 0 bozuk üçgen) durumdadır.

---

## 3. Elektronik, İşlemci ve Sensör Yerleşim Haritası

| Bileşen / Modül | Konum / Parça | Montaj Ölçüsü & Bağlantı |
| :--- | :--- | :--- |
| **FC + 4-in-1 ESC Stack** | `01_lower_chassis` merkez (`x=0, y=0`) | `4 mm` yükseltilmiş soğutma ayakları; **30.5×30.5 mm (M3)** + **20×20 mm (M2)** delikler, altta M3 altıgen somun yuvaları ve 5'li soğutma ızgarası |
| **Raspberry Pi Zero 2 W** | `02_upper_deck` merkez (`x=0, y=+10 mm`) | `65×30 mm` kart alanı, **58×23 mm M2.5** yükseltilmiş ayaklar, altta soğutma ve UART kablo kanalları |
| **FPGA / Yardımcı Kart Rayı** | `02_upper_deck` merkez (`x=±17 mm`) | **54×23 mm** paralel montaj slotları (Sipeed Tang Nano 9K/20K, iCE40 vb. küçük kartlara uyumlu) |
| **5V / 3A UBEC Regülatör** | `02_upper_deck` sağ cep (`x=+33, y=+2 mm`) | `20×18 mm` gömme yuva |
| **Optical Flow + ToF/LiDAR** | `01_lower_chassis` ön alt (`x=0, y=+71 mm`) | `34×13.8 mm` iç cep, **26×10.5 mm** açık alt optik pencere, **24 mm & 30 mm M2** delikleri (Matek 3901-L0X / MTF-01), LiPo stoperinin önünde güvenli koruma çerçevesi |
| **ELRS Alıcı + T-Anten** | `01_lower_chassis` sağ yan (`x=+35, y=0`) & arka | `21.5×15.5 mm` sabitleme raylı cep; arka tamponda `x=±16 mm` çift **T-anten klipsi** |
| **VTX / Telemetri + SMA** | `01_lower_chassis` sol yan (`x=-36, y=0`) & üst arka | **20×20 mm M2** ayaklar (`28×28 mm` alan); `02_upper_deck` arkasında `Ø6.5 mm` SMA konnektör kulakçığı |
| **M10 GPS + Pusula** | `06_gps_mast` tepe çanağı (`y=-72, z=+101 mm`) | `25.8×25.8 mm` kare yuva (BZ-251 / M10Q-5883), arkadan kablo kanalı, `02_upper_deck` içine 2× M3 kilitli soket |
| **Ön Kamera + İleri ToF** | `07_nose_camera_pod` (`y=+94 mm` burun) | **19×19 mm** Mikro FPV / RPi kamera yanakları (`0°–25°` açı slotlu) + alt çenede `16×10 mm` ileri engel sensörü penceresi |
| **XT60 + 1000 µF Kondansatör + Buzzer** | `01_lower_chassis` arka kuyruk (`y=-62..-94 mm`) | `16.2×8.4 mm` panel tipi XT60E-M yuvası (2× M2.5), `Ø10.6 mm` kondansatör beşiği, `Ø12.6 mm` aktif buzzer yuvası |
| **Batarya (4S 3300–5200 / 6S LiPo)** | `01_lower_chassis` alt göbek (`y=-13 mm`) | İniş kemerleri arası **51 mm** genişlik, alt gergi kirişinin `24 mm` üzerinde korumalı konum, `x=±23.5 mm` / `y=-36, +24 mm` konumunda **24 mm** cırt bant için 4 adet çift geçişli slot |
| **Geniş Devrilme Önleyici İniş Sistemi** | `05a_landing_arch` (×2) + `05b_skid_runner` (×2) | **192 mm** merkez iz genişliği, şasi altında `10.4×12.4×2.2 mm` kilitli geçme cep + M3 pirinç insert; alt gergi kirişi + darbe emici bacak slotları; 4 noktalı sallanma önleyici kayak tabanı + `25°` kalkık uçlar |

---

## 4. Hırdavat ve Bağlantı Elemanları (BOM)

| Bağlantı Noktası | Vida / Somun | Adet |
| :--- | :--- | :---: |
| **Kollar (`04_cf_truss_arm` → `01_lower_chassis`)** | **M3 × 25 mm** imbus vida + **M3** fiberli somun (alt altıgen yuvalara) | 8 set |
| **Üst Güverte (`02_upper_deck` → `01_lower_chassis`)** | **M3 × 10 mm** vida + **M3×5×4 mm** pirinç heat-set insert | 6 set |
| **İniş Kemerleri (`05a_landing_arch` → `01_lower_chassis`)** | **M3 × 12 mm** imbus vida + **M3×5×4 mm** pirinç heat-set insert | 4 set |
| **Kayak Tabanları (`05a_landing_arch` → `05b_skid_runner`)** | **M3 × 22 mm** vida + **M3** fiberli somun (dış altıgen yuvalara) | 4 set |
| **Kanopi (`03_aero_canopy` → `02_upper_deck`)** | **M3 × 8 mm** vida + **M3×5×4 mm** pirinç heat-set insert | 4 set |
| **Burun Kamera Podu (`07_nose_camera_pod` → Şasi)** | **M3 × 10 mm** vida + **M3×5×4 mm** pirinç heat-set insert | 2 set |
| **GPS Direği (`06_gps_mast` → `02_upper_deck`)** | **M3 × 10 mm** vida + **M3** somun | 2 set |
| **FC + ESC Stack** | **M3 × 25 mm** vida + silikon titreşim takozu + **M3** somun | 4 set |
| **Pi Zero 2 W / FPGA / Optical Flow / VTX / Kamera** | **M2.5 × 6 mm** (4× Pi + 2× XT60) & **M2 × 6 mm** vidalar | ~18 adet |
| **Motorlar (×4)** | Motorla gelen **M3 × 8 mm** vidalar (Threadlocker / Loctite mavi önerilir) | 16 adet |
| **Batarya Sabitleme** | **20–24 × 300 mm** kaymaz cırt (Velcro) LiPo kayışı | 2 adet |

---

## 5. Karbon Fiber Filament 3D Baskı Ayarları ve 3 Tablalı Baskı Planı

* **Nozul:** Mutlaka **0.4 mm veya 0.6 mm Sertleştirilmiş Çelik (Hardened Steel)** nozul *(pirinç nozul CF filamentte 1 makarada aşınır)*.
* **Filament Önerisi:** Kollar, alt şasi ve motor yatakları için **PETG-CF, ASA-CF veya PA-CF (Naylon)** tercih edin *(PLA-CF sıcakta ve güneş altında motor ısısıyla yumuşayabilir)*.
* **Dilimleyici (Slicer) Ayarları:**
  * Katman yüksekliği: **0.20 mm**
  * Duvar (Wall Loops): **3–4 duvar** *(kollar ve alt şaside 4 duvar)*
  * Üst/Alt katman: **4–5 katman**
  * Dolgu (Infill): **%25 Gyroid**
  * Destek (Support): **Kapalı (Support-free)** — `04_cf_truss_arm` ve `03_aero_canopy` üzerindeki tüm kesitler ve panjurlar 45° kendini taşıyacak açıdadır.
* **3 Tablalı Baskı Planı (220 × 220 mm):**
  1. **Tabla 1:** `01_lower_chassis.stl` + `06_gps_mast.stl` + `07_nose_camera_pod.stl`
  2. **Tabla 2:** `02_upper_deck.stl` + `03_aero_canopy.stl`
  3. **Tabla 3 (ve 4):** `04_cf_truss_arm_x4.stl` (×4), `05a_landing_arch_x2.stl` (×2), `05b_skid_runner_x2.stl` (×2)

---

## 6. Blender 4.5 + Skills + Addon İş Akışı ve Proje Dosyaları

* **Canlı Düzenleme (Non-Destructive Stack):** [aero_cf450_assembly.blend](cad/aero_cf450_assembly.blend) dosyasında tüm basılabilir parçalar üzerinde `HS_Bevel` (`MITER_ARC`) ve `HS_WeightedNormal` modifiye yığını canlıdır; **HardOps / MESHmachine** ile doğrudan düzenlenebilir.
* **Materyal ve Çıkartmalar:** 3K Twill & Forged Carbon prosedürel PBR materyaller + `TX_Curvature` kenar aşınma/gölge katmanları ve **DECALmachine Aircraft** şablonları (`Showcase_Decals` koleksiyonu) **Cycles OPTIX** ile stüdyo ışığında render edilmiştir.
* Blender Ana Montaj Dosyası: [aero_cf450_assembly.blend](cad/aero_cf450_assembly.blend)
* Parametrik CAD Oluşturma Betiği: [build_aero_cf450.py](scripts/build_aero_cf450.py)
* STL Doğrulama Betiği: [verify_stls.py](scripts/verify_stls.py)
* Görselleştirme Betikleri: [render_showcase.py](scripts/render_showcase.py), [render_qa_sheets.py](scripts/render_qa_sheets.py)
* Render Görselleri:
  * [hero_assembled.png](renders/hero_assembled.png)
  * [exploded_view.png](renders/exploded_view.png)
  * [bottom_and_interior.png](renders/bottom_and_interior.png)
  * [print_bed_layout.png](renders/print_bed_layout.png)

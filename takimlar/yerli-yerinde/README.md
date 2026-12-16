# Yerli Yerinde

Yerli Yerinde, 12 gözlü bir montaj kitini tek bir doğru örnekle karşılaştırarak **eksik, fazla ve yanlış parçaları** işaretler. Parça sayısı doğru olsa bile yerleri karışan iki ya da üç parçayı ayırır ve operatöre adım adım düzeltme önerisi verir.

> **60 saniyelik prova** · [Kurulumdan](#kurulum-ve-çalıştırma) sonra `takimlar/yerli-yerinde` klasörüne girin. Windows üzerinde [Yerli-Yerinde-Baslat.cmd](Yerli-Yerinde-Baslat.cmd) dosyasını, Linux veya macOS üzerinde `python3 baslat.py` komutunu çalıştırın. Sentetik prova kamera izni istemeden açılır.
> 1. **İkili yer değişimi (eşit parça sayısı)** · **Yer Değişimi** senaryosunu seçin. Parça sayısı referansla aynı olduğu hâlde iki yanlış göz işaretlenir. **Yer Değiştir** aracıyla A2 ve B3 gözlerine dokunun. Model değişen kareyi yeniden işler ve `KİT TAMAM` kararını verir.
> 2. **Üçlü karışıklık** · **Doğru** senaryosuna geçip **Yer Değiştir** aracıyla önce A1 ve A2, ardından A2 ve A3 gözlerini değiştirin. Ekrandaki iki öneriyi sırayla uygulayın. Model her adımda yeni görüntüyü yeniden değerlendirir. [330 düzenin sınanması ve sınırlar](docs/DONGU.md)

![Karışık prova senaryosunda A2 eksik, B3 yanlış ve C2 fazla](docs/prova.png)

## Problem ve kullanım senaryosu

Parça sayısı tutsa da yanlış göze konulan bir bileşen, montaj sırasında duraklamaya veya yeniden paketlemeye yol açar. Atölyede doğru kiti hazırlayan operatör tek bir referans alır. Sonraki kitlerde model her gözü bu referansla karşılaştırır. Yeni bir kit düzeni için yeniden eğitim gerekmez.

Amaç, paket kapanmadan operatöre anlaşılır ve doğrudan uygulanabilir bir düzeltme sunmaktır. Canlı uygulamada kamera kareleri yalnızca bellekte tutulur ve diske yazılmaz. Doğrudan USB kamera modunda internet gerekmez. Tüm çıkarım, üretim görüntülerini dışarı göndermeden hedef kart üzerinde çalışacak biçimde tasarlandı.

## Donanım düzeneği

- **Hedef kart** · T3 Gemstone O1 (TI AM67A / J722S, 4× ARM Cortex-A53, 4 GB RAM, Dual C7x+MMA 4 TOPS).
- **Hizalama altlığı** · Dört köşesinde `DICT_4X4_50` ArUco işaretleri (`7, 13, 27, 41`) ve 55 mm aralıklı 12 göz bulunan A4 yatay altlık ([docs/altlik.pdf](docs/altlik.pdf)).
- **Girdi seçenekleri** ([src/app.py](src/app.py), [docs/CANLI.md](docs/CANLI.md))
  1. **Doğrudan kart USB kamerası (`cv2.VideoCapture`)** · O1 USB portuna bağlı standart UVC kamera, yalnızca kullanıcı başlattığında açılır.
  2. **Yerel tarayıcı kamerası (`getUserMedia`)** · Yalnızca yerel `127.0.0.1` sunucusuna bellek içi JPEG kare gönderir. Uzaktan O1 erişiminde SSH port yönlendirmesiyle tüm hizalama ve çıkarım O1 üzerinde çalışır.
  3. **Etkileşimli sentetik prova (`model/prova/`)** · Kamera izni istemeden 6 sentetik senaryo (`ok`, `missing`, `extra`, `swap`, `wrong`, `mixed`) ve hücre düzenleme ile gerçek motoru sınar.

Fiziksel O1 düzeneği fotoğrafı ve kart üzerindeki gerçek ölçüm, kart erişimi ile saha kurulumu tamamlandığında eklenecektir. Gerçek kamera saha adımları [docs/SAHA.md](docs/SAHA.md), O1 kurulumu [docs/O1.md](docs/O1.md) dosyasındadır.

## Kurulum ve çalıştırma

**Bilgisayarda prova** için Python 3.10–3.12 önerilir. Ortamda NumPy ve ArUco destekli OpenCV varsa başlatıcı doğrudan çalışır. Temiz bir Windows kurulumu için `takimlar/yerli-yerinde` klasöründe aşağıdaki komutları çalıştırın.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Yerli-Yerinde-Baslat.cmd
```

Linux veya macOS üzerinde aynı klasörde bir sanal ortam oluşturun.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 baslat.py
```

**O1 üzerinde** önce [kart hazırlığını](docs/O1.md) tamamlayın. Referans ortam T3 Gemstone OS Minimal v2026.1 (Ubuntu 22.04) ve `t3-gem-o1-edgeai 11.0` (`arm-tidl-j722s`, `t3-onnxruntime`, `/opt/t3-edgeai-env`) paketleridir. Referans imajda `ensurepip` bulunmadığı için sanal ortamı resmî ölçüm betiği gibi `--without-pip` ile oluşturun. Aşağıdaki komutları `takimlar/yerli-yerinde` klasöründe çalıştırın. Kartta sunucu açıkken ölçüm yapacaksanız önce Ctrl+C ile sunucuyu durdurun.

```bash
# Kurulum (O1 üzerinde sistem t3-onnxruntime paketini koruyarak)
source /opt/t3-edgeai-env
python3 -m venv --system-site-packages --without-pip "$HOME/.venvs/yerli-yerinde"
source "$HOME/.venvs/yerli-yerinde/bin/activate"
python3 -m pip install -r requirements.txt

# Kartı ve TIDL motorunu tek sentetik çiftle sınayın
python3 src/o1_hazir.py

# Yerel kontrol istasyonunu çalıştırma (127.0.0.1:8080, stdlib HTTP)
python3 src/app.py --host 127.0.0.1 --port 8080 --backend auto

# Ctrl+C ile istasyonu durdurun, ardından depo kökünden resmî ölçümü başlatın
deactivate
cd ../..
python3 olcum/kontrol.py --takim yerli-yerinde
sudo python3 olcum/calistir.py --takim yerli-yerinde
```

Kart kontrolünde hata alırsanız [çıkış kodları tablosuna](docs/O1.md#tek-komutla-ilk-kontrol) bakın. Uygulama `auto` modunda CPU ile de açılır. TIDL doğrulaması için `o1_hazir.py` komutunun başarıyla tamamlanması ve kartın teyit edilmesi gerekir.

[Canlı kullanım ve SSH tüneli](docs/CANLI.md) · [O1 kurulumu ve ölçüm](docs/O1.md) · [Tek komutlu O1 kanıt aracı](src/kart_olc.py) · [Teslim hazırlıkları](docs/TESLIM.md)

## Model

- **Mimari** · Sıfırdan eğitilmiş kompakt tam evrişimli (fully convolutional) gömme ağı ([training/train.py](training/train.py)). Üç adet `stride=2` evrişim bloğu (`3→16`, `16→24`, `24→32`, `3×3`), üç adet `stride=1` blok (`32→48` `3×3`, `48→64` `1×1`, `64→80` `1×1`, her birinde `BatchNorm2d + ReLU`), ardından üç ardışık `AvgPool2d(2, 2)` ve `Conv2d(80→32, 1×1)` yer alır. Toplam **35.936 parametre** içerir. Sabit girdi `rgb` (`float32`, `[0..1]`, 1 − beyaz dengeli RGB, NCHW `1×3×192×256`), sabit çıktı `slots` (`float32`, `1×32×3×4`) biçimindedir. Kanal 0 doluluk lojitini, kanallar 1..31 CPU tarafında birim uzunluğa getirilen parça vektörünü taşır. Dinamik şekil ve özel operatör yoktur.
- **Model biçimi** · Statik ONNX (`opset 12`). İlk dışa aktarımda PyTorch ve OpenCV arasındaki en büyük mutlak fark `5,72e-6` oldu. 8×8 ortalama havuzlama, aynı ağırlıklarla ardışık üç 2×2 adıma ayrıldı ve 288 çiftteki tüm kararlar korundu. TIDL 11.0 (AM67A / J722S) derlemesi [training/compile_tidl.py](training/compile_tidl.py) ile yapılır.
- **Model dosyaları** · [model/yerli-yerinde.onnx](model/yerli-yerinde.onnx) (~144 KB) ve eğitim özeti [model/yerli-yerinde.json](model/yerli-yerinde.json) doğrudan repoda yer alır.
- **Görev türü** · 12 gözlü tek örnekli (one-shot) görsel değişim ve parça doğrulama (`ok`, `missing`, `extra`, `wrong` sınıfları ile bire-bir eşleşmelerde yer değişimi ve taşıma önerisi). Karar eşiği `0,20` değeriyle [src/core.py](src/core.py) içindedir.
- **Başarım metriği ve gerekçesi** · **Hata makro F1** (`missing`, `extra`, `wrong` sınıflarının makro F1 ortalaması, [src/evaluate.py](src/evaluate.py)). Bir kitteki gözlerin çoğu normalde `ok` olduğundan salt doğruluk (accuracy) yanıltıcıdır. Hata makro F1 eksik, fazla ve yanlış parçaların kaçırılmamasını ve yanlış alarm üretilmemesini dengeli biçimde ölçer. Ek olarak sınıf bazlı F1, 12/12 tam eşleşme (`tam_eslesme`), kaçan kit, yanlış alarm, çizim/fotoğraf alt kırılımları ve piksel taban çizgisi (`piksel_makro_f1`) raporlanır.
- **Eğitim verisi** · Dış eğitim fotoğrafı kullanılmamıştır. Yalnızca [training/shapes.py](training/shapes.py) içindeki prosedürel `specimen(seed, side=64)` üreticisiyle `0..5999` tohum aralığında 6.000 sentetik parça silüeti, %20 boş göz, döndürme, kayma, yapay gölge, bulanıklık, aydınlatma gradyanı ve sensör gürültüsü artırmalarıyla oluşturulmuştur.
- **Test verisi** · [test-seti/](test-seti/) klasöründe toplam **288 örnek** (yan yana iki 4:3 görüntü, referans + kontrol çifti ve 12 gözlü `0..3` etiket vektörü) bulunur.
  - `192` çizim çiftini (`k000..k191`) eğitimden ayrı bir çizim programı olan [training/bench.py](training/bench.py) üretir. Test bölümünün parça kimlikleri ve rastgelelik tohumları ayrıdır. Benzer geometriler eğitimde de bulunabilir.
  - `96` fotoğraf parçalarından oluşturulan yapay kit çifti (`p000..p095`, `training/photo_pairs.py`) CC0 lisanslı `Gray3` gerçek bileşen fotoğraflarından (`1734` adet, SHA256 doğrulamalı), doğrulama bölümünden ayrı kaynak dosyalarla oluşturulmuştur.
  - Fotoğraf test ve doğrulama kaynakları piksel özetiyle ayrılır. İlk eşik denemesinde bulunan sekiz yinelenen kare ve düzeltilmiş doğrulama sonuçları [deney kaydında](docs/DENEY.md#kaynak-görüntüsü-denetimi) açıklanmıştır.
- **Eğitim süreci** · [training/train.py](training/train.py) ile `PyTorch 2.11.0+cu128` (`cuda`), `3600` adım, `boards_per_view=10` (120 göz/görünüm), `AdamW` + `OneCycleLR`, kontrastif (InfoNCE / kosinüs) + doluluk BCE kaybı, tohum `2026`, toplam süre `50,53` saniye ([model/yerli-yerinde.json](model/yerli-yerinde.json)).
- **AM67A derlemesi** · [INT16 çalışma dosyaları](model/artifacts/) pakete dahildir. TI 11.0 araçları ağın 16 ONNX düğümünü tek C7x alt grafiğine atadı. Kalibrasyonda 50 prosedürel tahta kullanıldı. [Derleme seçenekleri ve sınırlar](docs/TIDL.md)
- **İş bölümü** · Ağ TIDL yolunda C7x için derlenmiştir. ArUco hizalama, beyaz dengesi ve düzeltme kararları CPU üzerinde çalışır. `--backend auto` paket dosyaları ile `TIDLExecutionProvider` birlikte varsa TIDL seçer, yoksa OpenCV CPU kullanır. Kartta hızlandırıcıyı doğrulamak için `--backend tidl` seçin, bu yol hatada durur.
- **Hazır model kullanıldıysa** · Hazır veya ön-eğitimli ağırlık kullanılmamıştır. Model bu yarışma için sıfırdan eğitilmiştir.

## Sonuçlar

Aşağıdaki ölçümler bilgisayar CPU ve TI SDK 11.0 AM67A INT16 host emülasyonu ortamlarında yapılmıştır. Fiziksel T3 Gemstone O1 kartı ve gerçek kamera saha ölçümleri kart erişimi sonrasında eklenecektir.

| Sınama | Kapsam | Hata makro F1 | 12/12 tam eşleşme | Kaçan kit | Yanlış alarm |
|---|---|---:|---:|---:|---:|
| Ana test seti (OpenCV CPU, Win x86-64) | 288 çift (3.456 göz) | %99,29 | 282 / 288 | 3 / 216 | 0 / 72 |
| Aynı 288 çiftte piksel farkı taban çizgisi | 288 çift (3.456 göz) | %73,31 | — | — | — |
| Zor sentetik ayrık set ([ayri-test.json](docs/olcum-pc/ayri-test.json)) | 120 çift (yarı çözünürlük, sert gölge, JPEG) | %98,04 | 113 / 120 | 2 / 90 | 3 / 30 |
| Kör sentetik kamera sınaması (CPU ve TIDL INT16) | 240 çift (720p/1080p, 8 yeni nesne) | %99,92 | 239 / 240 | 0 / 160 | 0 / 80 |

**Hız ve TIDL eşitliği** · Windows x86-64 OpenCV 5.0 CPU üzerinde kaydedilen `evaluate.py` koşusunda ([sonuc.json](docs/olcum-pc/sonuc.json), 5 ısınma sonrası çift başına `encode(ref) + encode(now) + classify()`, `compare()` hariç) ana 288 çiftte ortalama süre `17,36` ms, p95 `22,21` ms ve saniyede `57,59` çift ölçüldü. [EYLEM.md](docs/EYLEM.md) içindeki `7,711 → 7,751` ms kaydı yalnızca `ORIG → V2` `compare()` ek yükünü ayırmak için yapılan ayrı bir PC CPU koşusudur; iki ayrı PC koşusu arasında hızlanma iddiası kurulmaz ve ikisi de fiziksel O1 hızını temsil etmez. TI SDK 11.0 INT16 host emülasyonu hem ana 288 çiftte (`0 / 3.456` göz farkı) hem de 240 çiftlik kör sentetik kamera sınamasında (`0 / 2.880` göz farkı, `0 / 240` eylem farkı) OpenCV CPU ile birebir aynı kararları verdi. [Altı derleme seçeneği ve ölçüm ortamı](docs/TIDL.md) · [Kör sentetik kamera raporu](docs/kor-kamera/RAPOR.md)

**Tek örnek eşleşmesi ve aynı sınıf kabulü farkı** · Model, her gözü referanstaki birebir aynı parçanın görünümüyle eşleştirir. Bu sayede eşit parça sayılı dizilimlerde yer değiştiren parçaları yakalar. Prova görsellerinde 66 ikili takas ve taşıma denemesinin tamamı doğru düzeltmeyi verdi. Buna karşılık aynı parça sınıfından farklı kasa, renk veya boyutta bileşenleri "sağlam" kabul etmek tek örnek eşleşmesinin kapsamı dışındadır. [72 çiftlik `farkli_kare` ek deneyinde](docs/DENEY.md#aynı-sınıftan-farklı-parçalar) farklı örnekleri aynı sınıf sayan kural altında sağlam kabul edilen 18 kitin tamamı uyarı aldı.

**Hata analizi** · Ana 288 çiftteki 6 göz hatasının tamamı yanlış parçanın kabul edilmesiydi. 3 kitte tek hata buydu, kalan 3 kit başka hataları sayesinde uyarı aldı. 240 çiftlik kör kamera sınamasında 24 olumsuz kontrol karesinin tamamı (`24 / 24`) reddedildi.

[Ölçüm dosyası](docs/olcum-pc/sonuc.json) · [Her örneğin tahmini](docs/olcum-pc/ayrinti.json) · [İki koşuyu doğrulama](docs/O1.md#iki-çalıştırma-arasındaki-farkı-bulma) · [Doğrudan eylem eşleştirme](docs/EYLEM.md) · [Veri ayrımı, deneyi tekrarlama ve sınırlar](docs/DENEY.md) · [Kör sentetik kamera raporu](docs/kor-kamera/RAPOR.md)

## Demo videosu

Fiziksel T3 Gemstone O1 üzerinde canlı video henüz çekilmedi. Kart ve kamera kurulumu tamamlandığında [65 saniyelik tek çekim planı](docs/TESLIM.md) ile [gerçek kamera saha protokolü](docs/SAHA.md) uygulanarak eklenecektir.

## Bu yarışmadaki katkı

Proje bu yarışma için geliştirilmiştir. Prosedürel tek-örnekli gömme ağı eğitimi, 12 gözlü A4 ArUco hizalama altlığı, çevrimdışı yerel tarayıcı kontrol istasyonu (`127.0.0.1` stdlib HTTP), hareket, işaret kaybı ve akış kesintisinde karar temizleme mekanizması ile TI SDK 11.0 (AM67A / J722S) TIDL derlemesi bu yarışma kapsamında sıfırdan oluşturulmuştur.

## Kullanılan yapay zekâ araçları

Kod geliştirme, mimari inceleme, doğrulama testleri ve Türkçe belgelendirme süreçlerinde yapay zekâ kodlama asistanları (Codex ve Antigravity CLI) kullanılmıştır.

## Takım ve lisans

- **Katılım** · Bireysel (`yerli-yerinde`)
- **Katılımcı bilgileri** · Başvuru formunda bildirilecektir (şartname md. 8 gereği repoda kişisel bilgi yer almaz).
- **Lisans** · Bu repodaki çalışmalar referans repodaki MIT lisans koşullarına tabidir. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.
- **Üçüncü taraf model, veri seti ve kütüphaneler**
  - `numpy` (BSD-3-Clause)
  - [OpenCV](https://github.com/opencv/opencv/blob/4.x/LICENSE) (Apache-2.0) ve [opencv-python-headless paketleme betikleri](https://github.com/opencv/opencv-python#licensing) (MIT)
  - `PyTorch` — yalnızca eğitim ortamı (BSD-3-Clause)
  - [ReportLab](https://pypi.org/project/reportlab/4.4.9/) (BSD) ve [DejaVu Sans](https://dejavu-fonts.github.io/License.html) (Bitstream Vera lisansı ve kamu malı DejaVu katkıları) yalnızca [altlık üretiminde](training/mat.py) kullanılır. Hazır PDF için bunları kurmak gerekmez.
  - [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) (MIT) ve [TI Edge AI SDK](https://www.ti.com/tool/PROCESSOR-SDK-AM67A) bileşenleri O1 referans ortamından gelir. TI paketleri kendi lisans koşullarına tabidir ve bu dizinde dağıtılmaz.
  - [Electronics Parts Dataset, Gray3](https://github.com/praneelchand10/Electronics-Parts-Dataset) · CC0 1.0. Fotoğraf bileşimlerinin kaynak verisidir. Temel ağın eğitiminde kullanılmadı.

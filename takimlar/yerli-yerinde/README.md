# Yerli Yerinde

**Sayı doğru. Peki her parça yerli yerinde mi?**

Yerli Yerinde, 12 gözlü bir montaj kitini tek bir doğru örnekle karşılaştırır. **Eksik, fazla ve yanlış parçaları** işaretler. Bir pul ile devre kartının yeri karıştığında hangi iki gözü değiştirmeniz gerektiğini de söyler.

> **Hızlı deneme** · ZIP dosyasının tamamını çıkarın. `takimlar/yerli-yerinde` klasörünü açın. Windows’ta [Yerli-Yerinde-Baslat.cmd](Yerli-Yerinde-Baslat.cmd) dosyasını çalıştırın. Diğer sistemlerde bağımlılıkları kurup `python3 baslat.py` çalıştırın. **Yer Değişimi** senaryosunu seçin. Ardından **Yer Değiştir** aracıyla A2 ve B3’e dokunun. Her adımda model değişen görüntüyü yeniden işler. Prova için kamera gerekmez.

**Üçlü karışıklığı deneyin.** Doğru senaryosundan başlayıp Yer Değiştir aracıyla önce A1 ve A2’yi, ardından A2 ve A3’ü değiştirin. Üç parça yanlış yerde kalır. Ekrandaki iki öneriyi sırayla uygulayın. Model her adımdan sonra tekrar kontrol eder. [330 düzenin sınanması ve sınırlar](docs/DONGU.md)

![Karışık prova senaryosunda A2 eksik, B3 yanlış ve C2 fazla](docs/prova.png)

## Problem ve kullanım senaryosu

Parça sayısı tutsa da yanlış yuva, montaj sırasında duraklamaya veya yeniden paketlemeye yol açabilir. Atölyede doğru kiti hazırlayan kişi referans alır. Sonraki kitlerde model her gözü bu referansla karşılaştırır. Yeni bir kit düzeni için tekrar eğitim gerekmez.

Amaç, paket kapanmadan operatöre anlaşılır bir düzeltme sunmaktır. Kamera kareleri canlı uygulamada bellekte tutulur. Doğrudan USB kamera modunda internet gerekmez. Bağlantı olmadan kullanabilmek ve üretim görüntülerini dışarı göndermemek için tüm çıkarım hedef kartta çalışacak şekilde tasarlandı.

## Donanım düzeneği

- **Hedef kart:** T3 Gemstone O1 (TI AM67A / J722S, 4× ARM Cortex-A53, 4 GB RAM, Dual C7x+MMA 4 TOPS).
- **Hizalama altlığı:** 4 köşesinde `DICT_4X4_50` ArUco işaretleri (`7, 13, 27, 41`) ve 55 mm aralıklı 12 göz bulunan A4 yatay altlık ([docs/altlik.pdf](docs/altlik.pdf)).
- **Girdi seçenekleri ([src/app.py](src/app.py), [docs/CANLI.md](docs/CANLI.md)):**
  1. **Doğrudan kart USB kamerası (`cv2.VideoCapture`):** O1 USB portuna bağlı standart UVC kamera (bilinçli kullanıcı başlatmasıyla açılır).
  2. **Yerel tarayıcı kamerası (`getUserMedia`):** Yalnızca yerel `127.0.0.1` sunucusuna bellek içi JPEG kare gönderir; uzaktan O1 erişiminde SSH port yönlendirmesiyle tüm hizalama ve çıkarım O1 üzerinde çalışır.
  3. **Etkileşimli sentetik prova (`model/prova/`):** Açılışta kamera izni istemeden 6 sentetik senaryo (`ok`, `missing`, `extra`, `swap`, `wrong`, `mixed`) ve hücre özelleştirme ile gerçek motoru sınar.

Fiziksel O1 düzeneği fotoğrafı, kart erişimi ve saha kurulumu tamamlandığında `docs/` altına eklenecektir. Saha doğrulama adımları [docs/SAHA.md](docs/SAHA.md), O1 kurulumu [docs/O1.md](docs/O1.md) dosyasındadır.

## Kurulum ve çalıştırma

**Bilgisayarda prova** için Python 3.10–3.12 önerilir. Mevcut Python ortamınızda NumPy ve ArUco destekli OpenCV varsa başlatıcıyı doğrudan kullanabilirsiniz. Temiz bir Windows kurulumu için proje klasöründe aşağıdaki komutları çalıştırın.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Yerli-Yerinde-Baslat.cmd
```

**O1 üzerinde** önce [kart hazırlığını](docs/O1.md) tamamlayın. Aşağıdaki komutları kendi fork’unuzdaki `takimlar/yerli-yerinde` klasöründe başlatın. Kartta sunucu açıkken ölçüm yapacaksanız önce Ctrl+C ile sunucuyu durdurun.

Referans ortam: T3 Gemstone OS Minimal v2026.1 (Ubuntu 22.04) + `t3-gem-o1-edgeai 11.0` (`arm-tidl-j722s`, `t3-onnxruntime`, `/opt/t3-edgeai-env`).

Komutları `takimlar/yerli-yerinde` dizininde başlatın. Referans imajda `ensurepip` bulunmadığından sanal ortamı resmî ölçüm betiği gibi `--without-pip` ile oluşturun. Kurulum tamamlandıktan sonra uygulama internet bağlantısı olmadan çalışır.

```bash
# Kurulum (O1 üzerinde sistem t3-onnxruntime paketini koruyarak)
source /opt/t3-edgeai-env
python3 -m venv --system-site-packages --without-pip "$HOME/.venvs/yerli-yerinde"
source "$HOME/.venvs/yerli-yerinde/bin/activate"
python3 -m pip install -r requirements.txt

# Kartı ve TIDL motorunu tek sentetik çiftle sınayın.
python3 src/o1_hazir.py

# Yerel kontrol istasyonunu çalıştırma (127.0.0.1:8080, stdlib HTTP)
python3 src/app.py --host 127.0.0.1 --port 8080 --backend auto

# Ctrl+C ile istasyonu durdurun. Ardından depo kökünden resmî ölçümü başlatın.
deactivate
cd ../..
python3 olcum/kontrol.py --takim yerli-yerinde
sudo python3 olcum/calistir.py --takim yerli-yerinde
```

**Kart kontrolünde hata alırsanız** [çıkış kodları tablosuna](docs/O1.md#tek-komutla-ilk-kontrol) bakın. Uygulama `auto` modunda CPU ile açılabilir. TIDL doğrulaması için `o1_hazir.py` komutunun başarıyla tamamlanması ve kartın teyit edilmesi gerekir.

[Canlı kullanım ve SSH tüneli](docs/CANLI.md) · [O1 kurulumu ve ölçüm](docs/O1.md) · [Teslim hazırlıkları](docs/TESLIM.md)

## Model

- **Mimari:** Sıfırdan eğitilmiş kompakt tam evrişimli (fully convolutional) gömme ağı ([training/train.py](training/train.py)). Üç adet `stride=2` evrişim bloğu (`3→16`, `16→24`, `24→32`, `3×3`), üç adet `stride=1` blok (`32→48` `3×3`, `48→64` `1×1`, `64→80` `1×1`, her birinde `BatchNorm2d + ReLU`), ardından üç ardışık `AvgPool2d(2, 2)` ve `Conv2d(80→32, 1×1)`. Toplam **35.936 parametre**. Sabit girdi `rgb` (`float32`, `[0..1]`, 1 − beyaz dengeli RGB, NCHW `1×3×192×256`), sabit çıktı `slots` (`float32`, `1×32×3×4`: kanal 0 doluluk lojiti, kanallar 1..31 CPU tarafında birim uzunluğa getirilen parça vektörü). Dinamik şekil ve özel operatör yoktur.
- **Model biçimi:** Statik ONNX (`opset 12`). İlk dışa aktarımda PyTorch ve OpenCV arasındaki en büyük mutlak fark `5.72e-6` oldu. 8×8 ortalama havuzlama, aynı ağırlıklarla ardışık üç 2×2 adıma ayrıldı. 288 çiftteki tüm kararlar korundu. Opsiyonel TIDL 11.0 (AM67A / J722S) derlemesi için [training/compile_tidl.py](training/compile_tidl.py) sağlanmıştır.
- **Model dosyaları:** [model/yerli-yerinde.onnx](model/yerli-yerinde.onnx) (~144 KB) ve eğitim özeti [model/yerli-yerinde.json](model/yerli-yerinde.json) doğrudan repoda yer alır.
- **Görev türü:** 12 gözlü tek örnekli (one-shot) görsel değişim ve parça doğrulama (`ok`, `missing`, `extra`, `wrong` + bire-bir eşleşmelerde yer değişimi ve taşıma önerisi; karar eşiği `0.20` [src/core.py](src/core.py) içinde).
- **Başarım metriği ve gerekçesi:** **Hata makro F1** (`missing`, `extra`, `wrong` sınıflarının makro F1 ortalaması, [src/evaluate.py](src/evaluate.py)). Bir kitteki gözlerin çoğu normalde `ok` olduğundan salt doğruluk (accuracy) yanıltıcıdır; hata makro F1 eksik, fazla ve yanlış parçaların hiçbirini kaçırmamayı ve yanlış alarm üretmemeyi dengeli biçimde ölçer. Ek olarak sınıf bazlı F1, 12/12 tam eşleşme (`tam_eslesme`), kaçan kit, yanlış alarm, çizim/fotoğraf alt kırılımları ve piksel taban çizgisi (`piksel_makro_f1`) raporlanır.
- **Eğitim verisi:** Dış eğitim fotoğrafı kullanılmamıştır. Yalnızca [training/shapes.py](training/shapes.py) içindeki prosedürel `specimen(seed, side=64)` üreticisiyle `0..5999` tohum aralığında 6.000 sentetik parça silüeti, %20 boş göz, döndürme, kayma, yapay gölge, bulanıklık, aydınlatma gradyanı ve sensör gürültüsü artırmalarıyla oluşturulmuştur.
- **Test verisi:** [test-seti/](test-seti/) klasöründe toplam **288 örnek** (yan yana iki 4:3 görüntü: referans + kontrol çifti ve 12 gözlü `0..3` etiket vektörü, 4 sınıf: `ok`, `missing`, `extra`, `wrong`) bulunur:
  - `192` çizim çifti (`k000..k191`, `training/bench.py`): eğitimde bulunmayan bağımsız parça ailesi, ayrık kimlik/tohum (`test` bölümü) ve kamera/ışık/gürültü değişimleri.
  - `96` fotoğraf parçalarından oluşturulan yapay kit çifti (`p000..p095`, `training/photo_pairs.py`): CC0 lisanslı `Gray3` gerçek bileşen fotoğraflarından (`1734` adet, SHA256 doğrulamalı) doğrulama bölümünden ayrı kaynak dosyalarla üretilmiştir.
  - Eğitim yalnızca prosedürel görüntüler kullanır. Fotoğraf test ve doğrulama kaynakları piksel özetiyle ayrılır. İlk eşik denemesinde bulunan sekiz yinelenen kare ve düzeltilmiş doğrulama sonuçları [deney kaydında](docs/DENEY.md#kaynak-görüntüsü-denetimi) açıklanmıştır.
- **Eğitim süreci:** [training/train.py](training/train.py) ile `PyTorch 2.11.0+cu128` (`cuda`), `3600` adım, `boards_per_view=10` (120 göz/görünüm), `AdamW` + `OneCycleLR`, kontrastif (InfoNCE / kosinüs) + doluluk BCE kaybı, tohum `2026`, toplam süre `50.53` saniye ([model/yerli-yerinde.json](model/yerli-yerinde.json)).
- **AM67A derlemesi** · [INT16 çalışma dosyaları](model/artifacts/) pakete dahildir. TI 11.0 araçları ağın 16 ONNX düğümünü tek C7x alt grafiğine atadı. Kalibrasyonda 50 prosedürel tahta kullanıldı. [Derleme seçenekleri ve sınırlar](docs/TIDL.md)
- **İş bölümü** · Ağ TIDL yolunda C7x için derlenmiştir. ArUco hizalama, beyaz dengesi ve düzeltme kararları CPU üzerinde çalışır. `--backend auto` paket dosyaları ile `TIDLExecutionProvider` birlikte varsa TIDL seçer. Bunlardan biri yoksa OpenCV CPU kullanır. Kartta hızlandırıcıyı doğrulamak için `--backend tidl` seçin. Bu yol hatada durur.
- **Hazır model kullanıldıysa:** Hazır veya ön-eğitimli ağırlık kullanılmamıştır; model bu yarışma için sıfırdan eğitilmiştir.

## Sonuçlar

**Bilgisayar ölçümü** · Windows x86-64, OpenCV 5.0 CPU, 288 referans ve kontrol çifti, 3.456 göz. Fiziksel O1 ve canlı kamera ölçümleri bekliyor.

| Ölçüt | Sonuç |
|---|---:|
| Hata makro F1 | %99,29 |
| Aynı çiftlerde piksel farkı yöntemi | %73,31 |
| 12 gözün tamamı doğru | 282 / 288 |
| Hatalı kitte hiç uyarı verilmedi | 3 / 216 |
| Doğru kitte yanlış alarm | 0 / 72 |
| Çift başına ortalama ve p95 | 17,36 ve 22,21 ms |
| Saniyede işlenen çift | 57,59 |

**TIDL emülasyonu** · INT16 ve OpenCV CPU aynı 3.456 göz için aynı kararları verdi. Aşağıdaki sonuçları yorumlarken [altı derleme seçeneğini ve ölçüm ortamını](docs/TIDL.md) dikkate alın. Tablodaki süreler bilgisayarın CPU ölçümüdür.

Eşit sayıda parça bulunan iki farklı dizilimi ayırt etmek için ağ hem doluluğu hem görünümü öğrenir. 66 ikili takas ve taşıma denemesinin tümü prova görsellerinde doğru düzeltmeyi verdi. Testteki 6 göz hatasının tamamı yanlış parçanın kabul edilmesiydi. 3 kitte tek hata buydu. Kalan 3 kit başka hataları sayesinde uyarı aldı.

**Yeni görüntülerle sınama** · Model ve karar eşiği sabitlendikten sonra farklı tohumlarla üretilen [120 zor çiftte](docs/olcum-pc/ayri-test.json) çözünürlük yarıya indirildi, sert gölge ve JPEG sıkıştırması uygulandı. Hata makro F1 %98,04 oldu. 113 kitin tüm gözleri doğru sınıflandı. Hatalı 90 kitin 2’si kaçtı ve sağlam 30 kitin 3’ünde yanlış alarm oluştu. Bu sınama da yapay görüntülerle yapıldı.

**Kullanım sınırı** · Tek örnek görsel eşleşmesi, farklı kasa ve boyutları aynı parça sayan bir sınıf denetimi için yetersiz kaldı. [72 çiftlik ek deneyde](docs/DENEY.md#aynı-sınıftan-farklı-parçalar) bu kuralla sağlam sayılan 18 kitin hepsi uyarı aldı.

[Ölçüm dosyası](docs/olcum-pc/sonuc.json) · [Her örneğin tahmini](docs/olcum-pc/ayrinti.json) · [İki koşuyu doğrulama](docs/O1.md#iki-çalıştırma-arasındaki-farkı-bulma) · [Veri ayrımı, deneyi tekrarlama ve sınırlar](docs/DENEY.md) · [Kör sentetik kamera sınaması (240 çift, CPU ve TIDL)](docs/kor-kamera/RAPOR.md)

## Demo videosu

O1 üzerinde canlı video henüz çekilmedi. [65 saniyelik tek çekim planı ve ana depoya PR adımı](docs/TESLIM.md) ile [gerçek kamera saha protokolü](docs/SAHA.md) hazır.

## Bu yarışmadaki katkı

Proje bu yarışma için geliştirilmiştir. Prosedürel tek-örnekli gömme ağı eğitimi, 12 gözlü A4 ArUco hizalama altlığı, çevrimdışı yerel tarayıcı kontrol istasyonu (`127.0.0.1` stdlib HTTP), hareket ve işaret kaybında karar temizleme mekanizması ve TI SDK 11.0 (AM67A / J722S) TIDL derlemesi bu yarışma kapsamında sıfırdan oluşturulmuştur.

## Kullanılan yapay zekâ araçları

Kod geliştirme, mimari inceleme, doğrulama testleri ve Türkçe belgelendirme süreçlerinde yapay zekâ kodlama asistanları (Codex ve Antigravity CLI) kullanılmıştır.

## Takım ve lisans

- **Katılım:** Bireysel (`yerli-yerinde`)
- **Katılımcı bilgileri:** Başvuru formunda bildirilecektir (şartname md. 8 gereği repoda kişisel bilgi yer almaz).
- **Lisans:** Bu repodaki çalışmalar referans repodaki MIT lisans koşullarına tabidir; [LICENSE](LICENSE) dosyasına bakın.
- **Üçüncü taraf model, veri seti ve kütüphaneler:**
  - `numpy` (BSD-3-Clause)
  - [OpenCV](https://github.com/opencv/opencv/blob/4.x/LICENSE) (Apache-2.0) ve [opencv-python-headless paketleme betikleri](https://github.com/opencv/opencv-python#licensing) (MIT)
  - `PyTorch` — yalnızca eğitim ortamı (BSD-3-Clause)
  - [ReportLab](https://pypi.org/project/reportlab/4.4.9/) (BSD) ve [DejaVu Sans](https://dejavu-fonts.github.io/License.html) (Bitstream Vera lisansı ve kamu malı DejaVu katkıları) yalnızca [altlık üretiminde](training/mat.py) kullanılır. Hazır PDF için bunları kurmak gerekmez.
  - [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) (MIT) ve [TI Edge AI SDK](https://www.ti.com/tool/PROCESSOR-SDK-AM67A) bileşenleri O1 referans ortamından gelir. TI paketleri kendi lisans koşullarına tabidir ve bu dizinde dağıtılmaz.
  - [Electronics Parts Dataset, Gray3](https://github.com/praneelchand10/Electronics-Parts-Dataset) · CC0 1.0. Fotoğraf bileşimlerinin kaynak verisidir. Temel ağın eğitiminde kullanılmadı.

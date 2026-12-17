# agentsmd

**`AGENTS.md` dosyan yapay zeka ajanına yalan söylüyor olabilir. `agentsmd` bunu yakalar.**

Codex, Claude Code, Cursor ve Copilot gibi araçlar kodunuza dokunmadan önce `AGENTS.md` dosyasını okur. Ama bu dosya zamanla eskir: script'ler yeniden adlandırılır, klasörler taşınır, Makefile hedefleri silinir; ajan ise artık var olmayan komutları çalıştırmaya devam eder.

`agentsmd` bağımlılıksızdır ve iki iş yapar:

1. `agentsmd init`: Deponuzu okur (Python, Node/TS, Go, Rust, Makefile) ve gerçekte bulduğu komutlarla bir `AGENTS.md` taslağı üretir.
2. `agentsmd check`: `AGENTS.md` dosyanızı **depoyla karşılaştırarak** denetler: olmayan komutlar, olmayan yollar, sızdırılmış gizli anahtarlar, belirsiz tavsiyeler, eksik test komutu.

## Kurulum

```bash
pip install git+https://github.com/ahmetertn/agentsmd
```

## Kullanım

```bash
agentsmd init            # taslak AGENTS.md üretir
agentsmd check           # AGENTS.md dosyasını depoya göre denetler
agentsmd check --strict  # uyarılarda da hata ver
agentsmd rules           # tüm kuralları listeler
```

CI entegrasyonu ve kural tablosu için [İngilizce README](README.md) dosyasına bakın.

## Katkı

Yeni ekosistemler (Java/Gradle, .NET, PHP), yeni kurallar ve daha iyi sezgiler için katkılar açıktır: [CONTRIBUTING.md](CONTRIBUTING.md).

## Lisans

[MIT](LICENSE)

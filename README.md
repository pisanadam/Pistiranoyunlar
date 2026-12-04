# Pisan Oyunlar

Pisan'ın tarayıcı oyunları ve Android paketleri için statik indirme kataloğu.

## GitHub Pages

Dosyaları herkese açık deponun `main` dalına yükleyin. **Settings → Pages → Build and deployment → Source** menüsünden **GitHub Actions** seçin. **Actions → Oyun kataloğunu yayımla → Run workflow** ile ilk yayını başlatın. `main` güncellendiğinde ve altı saatte bir katalog yeniden hazırlanır.

## Yerelde çalıştırma

```sh
python3 scripts/build.py
python3 -m http.server 3000 --directory dist
```

Katalog her oyunun varsayılan dalındaki son commit'i kullanır. PisanKus Client için geliştiricinin Android sürümündeki doğrudan APK bağlantısı kullanılır. Mini Saha'nın çevrim dışı HTML dosyasına oyunun gerekli kadro, ses ve görsel dosyaları gömülür. POTA kapak görselleri oyunun kendi sürüm materyallerinden alınmıştır. Katalogdaki **Kaynak** bağlantıları kullanılan commit veya yayın sayfasını gösterir.

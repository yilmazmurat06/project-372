# Backend ↔ veritabanı entegrasyon sözleşmesi

Bu dosya Murat'ın backend kodunun beklediği arayüzü tanımlar. SQL uygulaması
Emre'nindir ve `db/` altında uygulanmıştır (`db/functions.sql`, `db/views.sql`, `db/roles.sql`);
bu sözleşmeye göre yazılmış ve `db/tests/` ile PostgreSQL 16'da sınanmıştır.

## Mevcut şema

Backend, repodaki 41 tabloyu ve kolon adlarını kullanır. İlişki/kısıt değişikliği
gerektirmez. PostgreSQL 16+, pgvector ve btree_gist gerekir. ODBC oturumlarında
veritabanının saat dilimi şirket saat dilimine (`Europe/Istanbul`) ayarlanmalıdır;
vekâlet, menü ve üyelik için `CURRENT_DATE` kullanılır. Saatli araç girişleri UTC
ofsetli ISO 8601 metin olarak bağlanır.

## Roller ve sınırlı okuma ihtiyaçları

Sekiz runtime havuzu tam olarak `workdesk_app`, `workdesk_hr`,
`workdesk_finance`, `workdesk_assets`, `workdesk_cafeteria`,
`workdesk_management`, `workdesk_reporting`, `workdesk_chatbot` ile bağlanır.
Backend bağlantıda `current_user`, `rolsuper`, `rolbypassrls` kontrol eder.
`workdesk_admin` normal trafik için kabul edilmez. Başka bir havuza otomatik
geçiş veya eksik izinleri aşan bir admin bağlantısı yoktur.

Yetki matrisi için ana kaynak `../YETKILENDIRME_MODELI.md` dosyasıdır. Ek olarak:

- App, HR, finance, assets, cafeteria, management; yazma transaction'ında
  güncel kullanıcıyı tekrar doğrulamak için `employee(employee_id, dept_id,
  is_active)`, `user_account(employee_id)`, `employee_role` ve `app_role`
  okur. Parola özeti yalnızca app giriş sorgusunda okunur.
- Finance ödeme transaction'ı; `request`, `expense_item`, `receipt_file`
  ve `exchange_rate` okur, ödemeyi ekler, talep durumunu günceller,
  notification/audit ekler. `request` satırını kilitler.
- HR çalışan hesabı açma/parola sıfırlama endpoint'i için `user_account`
  INSERT ve `username,password_hash` UPDATE ister. Uygulama rolü atayamaz.
- Chatbot; yalnızca iki izinli view üzerinden içerik okur. Oturum sahipliği
  ve kilitleme için `chat_session(session_id,employee_id)` SELECT,
  `last_message_at` UPDATE; chat_message ve chat_message_source INSERT ve
  dönen message_id için dar SELECT gerekir. Ham çalışan/masraf erişimi yoktur.
- Çalışan dizini için app havuzu `job_title(job_title_id,name)` okur. İK ve management
  hesap özetinde yalnız `employee_id,username,last_login_at` okuyabilir. Management,
  rol atama ve üyelik ekranları için çalışanın adını, soyadını ve unvan numarasını da okur.
  İletişim bilgileri ve izin bakiyesi yönetim okumalarında İK havuzuna aittir.
- INSERT ... RETURNING kullanılan anahtarlar için ilgili kolon SELECT izni,
  SERIAL/BIGSERIAL alanlarda gereken sequence USAGE izinleri gerekir.
- App fiş/kalem taslak silme, meal_rating upsert, notification okundu işareti
  ve sohbet sahiplik sorgularını yapar. Audit için yalnızca INSERT gerekir.
- Yönetim izinleri endpoint'e göre sabit havuza gider; bütün tablolar için
  genel yazma veya DELETE yetkisi beklenmez. İlişki silme yalnızca
  employee_role, menu_item, dish_allergen ve taslak expense_item içindir.

Uygulama rolleri yedidir: EMPLOYEE, PROJECT_LEAD, DEPT_HEAD, HR, FINANCE,
CAFETERIA, ADMIN. Ayrı bir IT rolü yoktur. ADMIN araç/yazılım yönetiminde
assets havuzunu kullanır; onayda yalnızca atandığı adımda karar verir ve
finans ödeme yetkisi kazanmaz. Onay kuralı türleri PROJECT_LEAD, DEPT_HEAD,
HR, FINANCE, ADMIN'dir. Masraf gönderimi diğer türler gibi PENDING'e geçer;
AI fiş kontrolü, ara AI durumu veya sonuç tablosu kullanılmaz.

## Atomik kaynak etkisi fonksiyonu

Backend aynı `workdesk_app` transaction'ında şu çağrıyı yapar:

```sql
SELECT public.workdesk_apply_request_effect(
  request_id bigint,
  actor_id integer,
  vehicle_id integer, -- araç son onayında seçilen araç; diğerlerinde NULL
  cancel boolean      -- yalnızca onaylı izin iadesinde TRUE
) AS status;
```

Fonksiyon `text` döndürür: izin/araç için `APPROVED`, yazılım için `FULFILLED`,
izin iptali için `CANCELLED`. Backend o sırada talep satırını kilitlemiş ve
son adıma kararı yazmış olur; talep hâlâ `PENDING` durumundadır. Fonksiyon
COMMIT/ROLLBACK yapmaz; çağıran transaction'ın parçasıdır. Beklenen kontroller:

1. Talep türü/durumu, aktif gerçek aktör ve son onayın tamamlandığı doğrulanır.
   Aktör kendi talebini onaylayamaz. App rolüne genel bakiye/lisans yönetimi açılmaz.
2. İzin: başlangıç yılının `leave_balance` satırı `FOR UPDATE` ile kilitlenir;
   `entitled_days - (used_days + day_count) >= -5` ve `balance_applied=FALSE`
   şartıyla used_days artırılır. Gün değerleri tam sayıdır (SMALLINT);
   balance_applied TRUE olur. Yıl aşan izin başlangıç yılından düşer.
3. İzin iptali: APPROVED durumu ve balance_applied TRUE kontrol edilir.
   Talep sahibi yalnızca `start_date > CURRENT_DATE` iken iptal edebilir.
   Başka bir çalışan yalnızca güncel HR rolüyle düzeltme yapabilir; HR kendi
   başlamış iznini iptal edemez. Aynı bakiye satırı kilitlenir, günler iade edilir,
   işaret FALSE olur. API'deki ayrı İK ucu gerekçe ve gerçek aktörü audit'e yazar;
   aynı app havuzunda çalışır, HR DB rolüne yeni EXECUTE yetkisi verilmez.
4. Araç: NULL olmayan, AVAILABLE durumundaki araç kilitlenerek atanır.
   Exclusion constraint zaman çakışmasını reddeder; geçmiş atama korunur.
5. Yazılım: `seat_count` kadar lisans, talep sahibi/ürünü/süresiyle açılır;
   birim maliyet katalog fiyatının o anki değeridir. Bitiş tarihi başlangıca
   `duration_months` ay eklenip bir gün çıkarılarak belirlenir.
6. Kaynak değişiklikleri actor_id ile audit edilir. Tekrar çağrı yeniden
   bakiye tüketemez/lisans açamaz. Hata tüm onay transaction'ını geri aldırır.

Fonksiyon güvenli sabit search_path, şema nitelemeleri, sınırlı owner,
PUBLIC EXECUTE iptali ve yalnızca app EXECUTE ile oluşturulmalıdır.
Backend'de fonksiyonun yerine çalışan ayrıcalıklı SQL alternatifi yoktur.
Fonksiyon eksikse son onay **503** ile geri alınır; sahte başarı dönmez.

## Kullanılan view arayüzleri

| View | Gereken kolonlar / filtre |
|---|---|
| v_department_monthly_spend | dept_id, month ve rapor değerleri; backend dept_id filtresi, month sıralaması uygular |
| v_chatbot_menu | cafeteria_name, menu_date, meal_period, dish_name, allergens; yalnızca ortak menü verisi |
| v_chatbot_policy | doc_id, chunk_no, title, version, content, embedding VECTOR(768); yalnızca is_active ve yürürlük tarihi gelmiş dokümanlar |

Bu view'lar eksikse ilgili endpoint 503 döner. Rapor API'si departman
harcamasını sunar. Emre'nin sekiz bağımsız [analitik SQL sorgusu](../db/queries)
ve [ölçüm sonuçları](../db/perf/RESULTS.md) DB demosu ve son rapor için hazırdır.

## Entegrasyon kabulü

`WORKDESK_INTEGRATION=1` ile testler yalnızca ayrı bir test veritabanında
çalıştırılır. Testler şema/rol yaratmaz, seed üretmez. En az bir aktif çalışan
fixture'ı beklenir. Rollback kontrolü geçici bir notification ekler, aynı
transaction'da görür, hata sonrası yeni bağlantıda bulunmadığını doğrular.
Yetki testleri WHERE FALSE ile veri değiştirmeden izin reddini ölçer.

Veritabanı tarafında doğrulanan kabul maddeleri (`db/tests/run.sh`): eşzamanlı iki izin onayında
−5 kilitlemesi, gerçek araç exclusion ihlali, son onay fonksiyonu ve lisans etkileri, tüm GRANT
sınırları. Python tarafının canlı ODBC üzerinden uçtan uca doğrulaması (`WORKDESK_INTEGRATION=1`, 9 test ve `tests/live_e2e.py`) 10 Kasım 2026'dan beri geçmektedir.

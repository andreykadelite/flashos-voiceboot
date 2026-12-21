# Сборка FlashOS и установщика

[English](../en/build.md) · [Главная](../../README.md)

После изменения встроенной справки выполните `python3 tools/write-help.py`. Тест сравнит руководство на USB с разделами голосовой справки. Для Windows используйте `python tools/write-help.py`.

Сначала собирается загрузочная Linux-среда, затем она упаковывается в EXE Windows. Состав Debian-репозиториев, метаданные компилятора и время сборки могут менять результат. Версии компонентов и контрольные суммы записаны в `metadata`; [указатель исходников](sources.md) объясняет, откуда получить нужные файлы. Исторические реестры ZIP сохраняют состав локальных упаковок и не обещают побайтового воспроизведения контейнеров или их наличия в релизах.

## Linux-среда

Клонируйте репозиторий и выберите нужный тег. Используйте отдельную Debian 13 x86-64 в виртуальной машине или WSL. Сценарии создают систему в `/opt/flashos-rootfs`; не направляйте их на корень работающей ОС. Для сборки и архивов понадобится не менее 20 ГБ свободного места.

Исходники FlashOS 2026.12.21.1 и установщика 1.0.12 доступны по тегу [`v2026.12.21.1-installer-1.0.12`](https://github.com/andreykadelite/flashos-voiceboot/tree/v2026.12.21.1-installer-1.0.12).

Для прогона графических тестов в Debian 13 установите зависимости из задания `desktop` в `.github/workflows/tests.yml`. В WSLg укажите X11 явно, чтобы GTK и xdotool использовали один экран. Запускайте в отдельной сборочной среде от root.

```sh
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C.UTF-8 GDK_BACKEND=x11
unset WAYLAND_DISPLAY
xvfb-run -a -s '-screen 0 1920x1080x24' python3 -m unittest discover -s tests -v
mkdir -p dist
xvfb-run -a -s '-screen 0 1920x1080x24' python3 tools/check-graphical.py
```

Чтобы получить исходники выпуска от 21 декабря, выполните команды ниже.

```sh
git clone https://github.com/andreykadelite/flashos-voiceboot.git
cd flashos-voiceboot
git checkout v2026.12.21.1-installer-1.0.12
```

Для другой версии выберите её тег. Из корня проекта выполните:

```sh
python3 tools/fetch-build-inputs.py
sudo bash build/setup-builder.sh
sudo bash build/build-system.sh
```

Загрузчик файлов сверяет SHA256 закреплённых Ventoy, SOF и текстов лицензий. Подготовке нужен интернет и root внутри сборочной среды. Списки пакетов находятся в `build/build-system.sh`, `build/install-hardware.sh`, `install-admin.sh` и `install-recovery.sh`. Сборщик получает указанную ревизию RHVoice с подмодулями, устанавливает SOF, копирует `src` и `boot`, убирает идентификаторы и журналы сборочного ПК, создаёт initrd/squashfs и правит конфигурацию GRUB Ventoy. Подписанные EFI-файлы сохраняются исходными.

Аппаратная поддержка сосредоточена в `build/install-hardware.sh`, который вызывается полной сборкой. `build/repack-system.sh` проверяет уже подготовленный аппаратный набор; изменения Debian-пакетов применяйте полной сборкой перед пересборкой образа. Ядро, несвободные firmware и Mesa устанавливаются из trixie-backports отдельным запросом; микрокод Intel/AMD, ALSA topology и дополнительные прошивки — из стабильной ветки. SOF 2026.09.2 накладывается из официального архива с закреплённой SHA256 через `build/install-sof.py`; лицензии и происхождение остаются в `/usr/share/doc/flashos`. Debian-пакет `firmware-sof-signed` служит базой и сохраняет собственную версию 2025.01-1.

Для переносимого live-образа явно задаётся `MODULES=most`. В initrd включается ранний микрокод обоих производителей: `IUCODE_TOOL_INITRAMFS=early`, `IUCODE_TOOL_SCANCPUS=no` и `AMD64UCODE_INITRAMFS=early`. Состав образа не ограничивается процессором сборочного компьютера. Аппаратные модули загружает udev; дополнительных DKMS-модулей и принудительных запретов драйверов нет.

При повторной упаковке `repack-system.sh` выполняет `depmod` и обновляет initrd для установленного ядра FlashOS. Версия работающего ядра Docker/WSL для этого не используется. Аппаратная проверка сравнивает экспортированные ядро и initrd с squashfs, проверяет бинарные индексы libkmod и полный план загрузки обязательных драйверов через `modprobe --show-depends` без загрузки модулей сборочного ПК. Отдельно проверяются PCI aliases AX211 и I219-V.

Результат: `dist/usb`, `dist/boot`, `dist/ventoy.disk.img.xz`, `dist/packages.tsv`. Не кладите в дерево упаковки свои ISO, настройки, резервные копии и отчёты. `tools/package-public-docs.py` копирует только публичную документацию. Тестовые ISO храните отдельно.

К [выпуску 2026.12.21.1](https://github.com/andreykadelite/flashos-voiceboot/releases/tag/v2026.12.21.1-installer-1.0.12) приложен только `FlashOS-Setup.exe`. Для самостоятельной сборки получите `dist` на этапе сборки Linux, затем соберите установщик в Windows по инструкции ниже.

Для установки на флешку запустите EXE. В каталоге `dist` лежат отдельные файлы сборки. Записывать этот каталог через Rufus или dd нельзя. [Что изменилось](release-2026.12.21.md).

Если вы изменили код FlashOS, выполните `build/repack-system.sh` в подготовленной Linux-среде. Сценарий `tools/verify-toolkit-build.py` сравнит исходники с файлами внутри squashfs и сохранит SHA256 образа. Упаковка остановится, если версия системы, образ или исходники не совпадут с отчётом. Отчёт создаётся для собранного образа; данные прежних образов для него не подходят.

Полная сборка Linux обращается к текущим индексам trixie/backports. Для пересборки старого Debian-пакета получите точные `.dsc`, исходные архивы и патчи по [указателю исходников](sources.md), затем используйте `dpkg-source -x` и `dpkg-buildpackage` в соответствующей Debian-среде. `metadata/debian-sources.json` содержит URL, имена и SHA256. `metadata/source-archives.json` сохраняет состав прежних локальных упаковок, включая `FlashOS-2026.10.12.1-hardware-sources.zip`; имя ZIP в этом реестре не означает наличие файла в GitHub Releases. Debian SHA256 сверяются с подписанными индексами deb-src, SOF — с закреплённой записью `metadata/build-inputs.json`. Пересборка EFI не воспроизводит подпись Debian или Ventoy: для изменённых загрузчиков нужна своя цепочка доверия.

## Повторная упаковка, терминал и указатель

Для обновления подготовленного live-root до версии 2026.12.21.1 установите
GTK/VTE и xinput для управления поддерживаемыми мышами и тачпадами:

```sh
sudo unshare --mount --propagation private bash -eu -c '
root=/opt/flashos-rootfs
mountpoint -q "$root/proc" || mount -t proc proc "$root/proc"
mountpoint -q "$root/sys" || mount --rbind /sys "$root/sys"
mountpoint -q "$root/dev" || mount --rbind /dev "$root/dev"
mount --make-rslave "$root/sys"
mount --make-rslave "$root/dev"
if [ "$(readlink "$root/etc/resolv.conf" || true)" = /run/NetworkManager/resolv.conf ]; then
    mkdir -p "$root/run/NetworkManager"
    touch "$root/run/NetworkManager/resolv.conf"
    mount --bind /etc/resolv.conf "$root/run/NetworkManager/resolv.conf"
    mount -o remount,bind,ro "$root/run/NetworkManager/resolv.conf"
fi
chroot "$root" apt-get update
bash build/install-terminal.sh
chroot "$root" apt-get install -y --no-install-recommends xinput
bash build/repack-system.sh
'
```

После перезапуска builder виртуальные файловые системы нужно подключить
заново. Этот пример создаёт их в отдельном пространстве подключений;
после завершения процесса они освобождаются автоматически. При следующих
изменениях только Python-кода повторите пример без установки пакетов и `apt-get update`.
Временное подключение DNS нужно очищенному live-root для установки пакетов;
оно доступно только для чтения и не попадает в образ (`run/*` исключён).
`repack-system.sh` проверяет подключения до изменения образа и останавливается
с понятной ошибкой при неподготовленном chroot.

Полная сборка вызывает этот этап автоматически. Он добавляет GTK 3, VTE,
PyGObject и мост ATK; Bash должен уже присутствовать. После изменения пакетов
обновите `metadata/debian-packages.json` и `metadata/packages.tsv`, проверьте
покрытие точных версий исходниками. `verify-terminal-build.py` проверяет
фактические пакеты, библиотеки и typelibs внутри squashfs; его результат
включается в общую сертификацию образа.

Новые модули `terminal_preferences.py` и `pointer_settings.py` автоматически копируются вместе со всеми `src/*.py`. Проверка образа сверяет каждый модуль, поэтому добавление настроек в исходниках требует повторной упаковки, а не только нового EXE. Терминал сохраняет параметры на FLASHBOOT в `flashos/terminal.json`; указатель — в разделе `pointer` файла `flashos/settings.json`. Пользовательские файлы настроек не должны попадать в production-payload.

В выпуске 2026.10.27.1 единственный дополнительный live-пакет — `xinput 1.6.4-1`; точные исходники и контрольные суммы перечислены в [указателе исходников](sources.md) и `metadata/debian-sources.json`. `tools/verify-runtime.py` проверяет команду xinput, а аппаратная сертификация — библиотеки libinput/Xcursor/Xfixes и модули USB HID, multitouch, PS/2 и I2C HID. Такая проверка состава не заменяет испытания конкретных мышей и тачпадов. Встроенный seed приложений от этих host-настроек не изменяется.

Для исходников 2026.12.21.1 пересоберите образ. Упаковщик сверяет версию, содержимое и контрольные суммы с результатом проверки текущей сборки.

## Среда приложений и соответствующие исходники

`build/install-app-store.sh` создаёт отдельный amd64 Debian root `/opt/flashos-app-runtime`, устанавливает Python/APT, Openbox, Orca, GNOME Terminal, eSpeak NG и звуковую сессию. До него должен завершиться `build/install-rhvoice.py`: среда приложений использует уже проверенный RHVoice из live-root. Полная сборка вызывает оба этапа в этом порядке. Реальная пользовательская `store.ext4` в сборку не входит.

`tools/provision-shared-speech.py` копирует из live-root те же двоичные файлы RHVoice 1.18.4, библиотеки, модуль `sd_rhvoice`, пять неизменённых наборов голосов и уведомления о лицензиях. Он сверяет копии по SHA256, проверяет зависимости обоих синтезаторов через `ldd` и получение списка голосов через протокол Speech Dispatcher. Манифест находится внутри среды в `var/lib/flashos-store/speech-runtime.json`. Отдельный пакет Debian RHVoice и другие версии моделей для среды приложений не устанавливаются.

`tools/repack-app-runtime.py` сохраняет очищенный seed в `/opt/flashos-rootfs/opt/flashos/app-runtime.tar.xz`; `app-runtime.json` содержит размер, SHA256 и UID 1000. Упаковщик проверяет версии пакетов и покрытие исходниками, исключает идентификаторы, DNS сборочного компьютера, журналы и временные каталоги. В сборке 2026.10.22.1 среда содержит 455 Debian-пакетов: относительно предыдущего seed добавлен только `espeak-ng` версии `1.52.0+dfsg-5`, без обновления или удаления прежних пакетов. Его исходники уже входят в существующий комплект исходных архивов. RHVoice копируется из live-root и не увеличивает число пакетов dpkg.

После подготовки пакетов для обновления голосов и seed без повторного обращения к APT выполните:

```sh
sudo python3 tools/provision-shared-speech.py --live /opt/flashos-rootfs \
  --runtime /opt/flashos-app-runtime
sudo python3 tools/repack-app-runtime.py --runtime /opt/flashos-app-runtime \
  --live /opt/flashos-rootfs
sudo bash build/repack-system.sh
```

При изменении версий других пакетов сначала обновите и проверьте соответствующие списки и архивы исходников. Пересборка seed не обновляет пользовательские хранилища: при их открытии `store_storage.py` подключает общие голоса только для чтения и библиотеки через RAM, сохраняя приложения, профили Orca и пользовательские библиотеки на флешке.

Списки пакетов среды приложений находятся в `metadata/app-runtime-packages.tsv` и `metadata/app-runtime-packages.json`. Соответствующие исходники всего host/runtime собираются по объединению точных source pairs:

```sh
sudo python3 tools/collect-debian-sources.py --root /opt/flashos-rootfs \
  --additional-root /opt/flashos-app-runtime --existing-sources metadata/debian-sources.json \
  --output build/publication/applications-sources
```

В builder должны быть включены совпадающие подписанные deb-src для trixie, updates, security и backports. `--reuse-directory` позволяет повторно использовать уже скачанные файлы после проверки SHA256. `FlashOS-2026.10.12.2-applications-sources.zip` — имя прежней локальной упаковки в реестре; актуальные адреса получения исходников приведены в [указателе](sources.md). Сохраняйте полный комплект для используемых версий. Лицензии пакетов остаются в `/usr/share/doc/*/copyright` внутри каждой среды.

## EXE Windows

Нужна Windows x64 и Python **3.12.10**. Установите обычный CPython в `build/installer/python312`, включая pip, файлы разработки и `LICENSE.txt`. Минимального embeddable ZIP недостаточно. Сценарий использует именно этот отдельный интерпретатор.

```powershell
& .\build\installer\python312\python.exe -m pip install -r installer/requirements-build.txt
& .\build\installer\python312\python.exe tools/fetch-build-inputs.py
.\tools\Build-Installer.ps1 -Mode onefile
```

Закреплены PySide6/Qt **6.11.2**, Nuitka **4.2.1**, zstandard **0.25.0** и ordered-set **4.1.0**. При первой сборке Nuitka скачивает свой MinGW; для опубликованного EXE использован MinGW 15.2. Сценарий упаковывает систему без дубликатов, записывает хеш манифеста в `installer/_release.py`, запускает тесты установщика и компиляцию. Результат — `release/FlashOS-Setup.exe` и SHA256.

Генератору `tools/build-installer-payload.py` нужны готовое дерево `dist`, Windows-архив Ventoy, публичные документы и лицензии. ISO исключаются. Исходный модуль записи — `installer/engine.ps1`; после его изменения `_release.py` должен быть сгенерирован заново. На целевом ПК Python не нужен: он встроен в EXE.

## Изменённые Qt и PySide6

DLL подключаются динамически. Разрешено менять LGPL-библиотеки и исследовать работу приложения для отладки таких изменений. Версии и адреса исходников использованных Qt base и PySide/Shiboken приведены в [указателе исходников](sources.md).

Соберите совместимые Qt/PySide6 по инструкциям из их архивов, установите полученные библиотеки и wheel в выделенный Python, затем выполните `Build-Installer.ps1 -Mode standalone`. В `build/installer/nuitka/entry.dist` можно заменить DLL Qt/PySide/Shiboken и плагины платформы/стиля согласованным совместимым набором и запустить EXE из этой папки. Для одного файла повторите сборку с `-Mode onefile` в изменённой среде. Проверка встроенных системных данных не запрещает замену Qt или пересборку приложения. Ключ издателя FlashOS для запуска изменённого установщика не требуется.

## Проверки без записи на физические диски

```sh
python3 -m unittest discover -s tests -v
python3 tools/check-publication.py
```

В Windows: `python -m unittest discover -s tests -p 'test_installer*.py' -v`. После подготовки зависимостей и встроенного набора `python tools/check-installer-qt.py` проверяет клавиатуру и размеры окна на вымышленных USB-устройствах. Результаты пишутся в `dist`, а не на флешку.

Для проверки загрузки распакуйте проверенный Linux-архив Ventoy в `tools/ventoy-1.1.17`. В Linux-среде выполните:

```sh
sudo python3 tools/make-test-disk.py --size-gib 4
python3 tools/vm.py bios
python3 tools/vm.py status
python3 tools/vm.py quit
```

Создаётся только файл `dist/flashos-test.img`; QEMU получает его, не физические диски. Одновременно запускайте одну VM. Режимы `uefi` и `secure` используют OVMF согласно `tools/vm.py`; регистрация ключа — отдельная настройка. Гостевым тестам восстановления нужны тестовые образы из соответствующих сценариев. Приёмочные скрипты с записью на настоящий USB не должны попадать в CI.

Для этих испытаний в Docker сборочному контейнеру нужны права на loop/mount и QEMU. В минимальном контейнере без работающего udev `make-test-disk.py` создаёт отсутствующие узлы разделов только после сверки loop с тестовым файлом и номеров устройств с sysfs. Не передавайте контейнеру физические диски. Проверка виртуального Wi-Fi через mac80211_hwsim не заменяет испытания конкретного PCI/USB-адаптера.

## Публикация изменённой версии

Сохраните имя автора и лицензию, отметьте свои изменения. Проверьте условия голосов и прошивок, приложите соответствующие исходники, уберите личные данные из live-среды и набора файлов, проведите проверки. В релизе FlashOS размещается EXE; исходники проекта и документация публикуются в Git. Укажите доступное место соответствующих сторонних исходников и сохраните контрольные суммы. `tools/export-system.py` создаёт ZIP системы. Большие сборочные файлы и личные копии USB не включайте в Git.

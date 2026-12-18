@echo off
chcp 65001 >nul
title Microsoft Online Bulgarian Neural TTS

echo Installing dependencies...
python -m pip install --upgrade edge-tts pygame

if errorlevel 1 goto error

echo.
echo Available Bulgarian online voices:
python -m edge_tts --list-voices | findstr /I "bg-BG"

echo.
echo Testing all Bulgarian online voices...

python -c "import asyncio, edge_tts, pygame, io; exec('async def main():\n pygame.mixer.init()\n voices = await edge_tts.list_voices()\n for v in voices:\n  if v[\"Locale\"] == \"bg-BG\":\n   print(\"Testing:\", v[\"ShortName\"])\n   audio = io.BytesIO()\n   async for chunk in edge_tts.Communicate(\"Здравейте! Това е тест на онлайн българския глас на Майкрософт.\", v[\"ShortName\"]).stream():\n    if chunk[\"type\"] == \"audio\":\n     audio.write(chunk[\"data\"])\n   audio.seek(0)\n   pygame.mixer.music.load(audio, \"mp3\")\n   pygame.mixer.music.play()\n   while pygame.mixer.music.get_busy():\n    await asyncio.sleep(0.1)\n   pygame.mixer.music.unload()\n pygame.mixer.quit()\nasyncio.run(main())')"

if errorlevel 1 goto error

echo.
echo SUCCESS
pause
exit /b 0

:error
echo.
echo ERROR: Check Python and Internet connection.
pause
exit /b 1

@echo off
echo ========================================
echo   Demarrage du systeme Bon de Commande
echo ========================================
echo.

REM Verifier si le dossier .venv existe
if not exist ".venv\Scripts\activate.bat" (
    echo ERREUR: Environnement virtuel .venv non trouve!
    echo Veuillez installer les dependances avec: pip install -r requirements.txt
    pause
    exit /b 1
)

echo Activation de l'environnement virtuel...
call .venv\Scripts\activate.bat

echo.
echo Lancement de l'application Flask...
echo L'application sera disponible sur: http://localhost:5000
echo Appuyez sur Ctrl+C pour arreter le serveur
echo.

REM Lancer Flask en mode debug
python app.py

pause


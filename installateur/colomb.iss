; colomb.iss — Installateur Windows de Colomb (Inno Setup 7).
;
; Ne pas compiler à la main : installateur\construire.py --installateur
; construit d'abord le dossier installable, puis appelle ISCC avec :
;   /DVersion=4.1.0              numéro de backend\VERSION
;   /DSource=<dist\Colomb-4.1.0> dossier installable
;   /DTextes=<dist\…-textes>     page de licence (AGPL) dans chaque langue
;
; Principes (installateur\LISEZMOI.md) :
; - par utilisateur, sans droits administrateur : %LOCALAPPDATA%\Programs\Colomb ;
; - les données (%LOCALAPPDATA%\Colomb, ou COLOMB_DATA_DIR comme pour Colomb)
;   ne sont jamais écrites ni supprimées, ni par l'installation, ni par la
;   mise à jour, ni par la désinstallation ;
; - Colomb ouvert : arrêté par « Quitter Colomb », par son adresse
;   (colomb-en-cours.json du dossier de données) ou, pour tout autre Colomb
;   lancé depuis le dossier du programme, par la fenêtre de son icône ; de
;   force après 30 s s'il vient du programme ; relancé après une mise à jour ;
; - anciens fichiers du programme supprimés avant la copie (aucun module périmé) ;
; - réinstallation possible dans le dossier par défaut après une désinstallation
;   incomplète (restes de Colomb seulement) ; la désinstallation dit s'il reste
;   des fichiers du programme, et garde toujours son journal ;
; - une version plus ancienne que celle installée est refusée.

#ifndef Version
  #error Compiler avec installateur\construire.py --installateur
#endif

; Identifiant de l'application : ne jamais le changer (c'est lui qui fait
; d'une nouvelle installation une mise à jour de la précédente).
#define AppIdGuid "0E927C2B-21F7-4275-BB24-0A2E12B7C5D0"
; Pour [Setup] : « {{ » y écrit une accolade.
#define AppIdSetup "{{" + AppIdGuid + "}"

[Setup]
AppId={#AppIdSetup}
AppName=Colomb
AppVersion={#Version}
AppPublisher=Fred Tourneur
AppPublisherURL=https://github.com/FredeHyeres/Colomb
AppSupportURL=https://github.com/FredeHyeres/Colomb/issues
AppUpdatesURL=https://github.com/FredeHyeres/Colomb/releases
AppCopyright=Copyright (C) 2025-2026 Fred Tourneur
VersionInfoVersion={#Version}
VersionInfoProductName=Colomb
VersionInfoCompany=Fred Tourneur
VersionInfoDescription=Colomb {#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DefaultDirName={autopf}\Colomb
DisableProgramGroupPage=yes
DirExistsWarning=no
ShowLanguageDialog=yes
SetupMutex=ColombInstallation
CloseApplications=yes
RestartApplications=no
OutputBaseFilename=Colomb-Setup-{#Version}
SetupIconFile={#Source}\frontend\images\colomb.ico
UninstallDisplayIcon={app}\frontend\images\colomb.ico
UninstallDisplayName=Colomb
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
SetupLogging=yes
; Journal d'Inno Setup aussi pour une désinstallation lancée depuis
; « Applications installées » ; lancée autrement, le [Code] tient le sien.
UninstallLogging=yes

[Languages]
; Traductions officielles d'Inno Setup. Le premier est celui d'une version de
; Windows dans une autre langue (comme les messages de Colomb).
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "{#Textes}\licence-en.txt"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"; InfoBeforeFile: "{#Textes}\licence-fr.txt"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"; InfoBeforeFile: "{#Textes}\licence-nl.txt"

[Messages]
; Page de licence : la GNU AGPL n'a pas à être « acceptée » pour utiliser
; Colomb (son article 9) ; elle est affichée, avec Suivant pour continuer.
en.WizardInfoBefore=License
en.InfoBeforeLabel=Colomb is free software, under the GNU AGPL version 3 or later. Please read this information before continuing.
fr.WizardInfoBefore=Licence
fr.InfoBeforeLabel=Colomb est un logiciel libre, sous licence GNU AGPL version 3 ou ultérieure. Lisez ces informations avant de continuer.
nl.WizardInfoBefore=Licentie
nl.InfoBeforeLabel=Colomb is vrije software onder de GNU AGPL-licentie, versie 3 of later. Lees deze informatie voordat u verdergaat.
; La désinstallation ne touche jamais aux données : le dire dès la question.
en.ConfirmUninstall=Do you want to uninstall %1?%n%nYour data (pigeons, photos, backups) will be kept.
fr.ConfirmUninstall=Voulez-vous désinstaller %1 ?%n%nVos données (pigeons, photos, sauvegardes) seront conservées.
nl.ConfirmUninstall=Wilt u %1 verwijderen?%n%nUw gegevens (duiven, foto's, back-ups) blijven bewaard.

[CustomMessages]
en.Description=Loft management: pigeons, pedigrees, races
fr.Description=Gestion de colombier : pigeons, pédigrées, concours
nl.Description=Hokbeheer: duiven, stambomen, wedvluchten
en.LancerColomb=Launch Colomb
fr.LancerColomb=Lancer Colomb
nl.LancerColomb=Colomb starten
en.ColombOuvert=Colomb is open. It will be closed during the installation, then restarted.%n%nYour data is not changed by the installation.
fr.ColombOuvert=Colomb est ouvert. Il va être fermé pendant l'installation, puis relancé.%n%nVos données ne sont pas modifiées par l'installation.
nl.ColombOuvert=Colomb is geopend. Het wordt tijdens de installatie gesloten en daarna opnieuw gestart.%n%nUw gegevens worden door de installatie niet gewijzigd.
en.ColombResteOuvert=Installation cancelled: Colomb was left open.
fr.ColombResteOuvert=Installation annulée : Colomb est resté ouvert.
nl.ColombResteOuvert=Installatie geannuleerd: Colomb is geopend gebleven.
en.ColombNeSArretePas=Colomb did not stop. Choose "Quit Colomb" in its menu, then try again.
fr.ColombNeSArretePas=Colomb ne s'est pas arrêté. Choisissez « Quitter Colomb » dans son menu, puis recommencez.
nl.ColombNeSArretePas=Colomb is niet gestopt. Kies « Colomb afsluiten » in het menu van Colomb en probeer het opnieuw.
en.VersionPlusRecente=Colomb %1 is already installed, a newer version than this one (%2).%n%nThe installation is cancelled: your data might not open with an older version.
fr.VersionPlusRecente=Colomb %1 est déjà installé, une version plus récente que celle-ci (%2).%n%nL'installation est annulée : vos données pourraient ne pas s'ouvrir avec une version plus ancienne.
nl.VersionPlusRecente=Colomb %1 is al geïnstalleerd, een nieuwere versie dan deze (%2).%n%nDe installatie wordt geannuleerd: uw gegevens zouden met een oudere versie mogelijk niet openen.
en.DossierRefuse=This folder already contains other files. Choose an empty folder, or the folder where Colomb is already installed.
fr.DossierRefuse=Ce dossier contient déjà d'autres fichiers. Choisissez un dossier vide, ou le dossier où Colomb est déjà installé.
nl.DossierRefuse=Deze map bevat al andere bestanden. Kies een lege map, of de map waarin Colomb al geïnstalleerd is.
en.DonneesConservees=Colomb has been uninstalled. Your data (pigeons, photos, backups) is kept in:%n%1%n%nIf you reinstall Colomb, it will find it again. To delete it permanently, delete this folder.
fr.DonneesConservees=Colomb a été désinstallé. Vos données (pigeons, photos, sauvegardes) sont conservées dans :%n%1%n%nSi vous réinstallez Colomb, il les retrouvera. Pour les supprimer définitivement, effacez ce dossier.
nl.DonneesConservees=Colomb is verwijderd. Uw gegevens (duiven, foto's, back-ups) blijven bewaard in:%n%1%n%nAls u Colomb opnieuw installeert, vindt het ze terug. Om ze definitief te verwijderen, wist u deze map.
en.DesinstallationIncomplete=Colomb has been uninstalled, but some program files could not be deleted (another program, an antivirus for example, may have been using them):%n%1%n%nYou can delete this program folder later, for example after restarting the computer.%n%nYour data (pigeons, photos, backups) is kept in:%n%2
fr.DesinstallationIncomplete=Colomb a été désinstallé, mais des fichiers du programme n'ont pas pu être supprimés (un autre programme, un antivirus par exemple, les utilisait peut-être) :%n%1%n%nVous pourrez effacer ce dossier du programme plus tard, par exemple après avoir redémarré l'ordinateur.%n%nVos données (pigeons, photos, sauvegardes) sont conservées dans :%n%2
nl.DesinstallationIncomplete=Colomb is verwijderd, maar sommige programmabestanden konden niet worden gewist (een ander programma, bijvoorbeeld een antivirusprogramma, gebruikte ze misschien):%n%1%n%nU kunt deze programmamap later wissen, bijvoorbeeld nadat u de computer opnieuw hebt opgestart.%n%nUw gegevens (duiven, foto's, back-ups) blijven bewaard in:%n%2

[Tasks]
; Coché par défaut.
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Avant la copie : anciens fichiers du programme, pour qu'aucun module périmé
; ne reste (le dossier est vide ou contient Colomb : voir DossierAccepte).
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\backend"
Type: filesandordirs; Name: "{app}\frontend"
Type: filesandordirs; Name: "{app}\LICENCES"
Type: files; Name: "{app}\LICENSE"
Type: files; Name: "{app}\langue-installation.txt"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
; pythonw.exe : pas de fenêtre noire.
Name: "{autoprograms}\Colomb"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\backend\colomb_bureau.py"""; WorkingDir: "{app}"; IconFilename: "{app}\frontend\images\colomb.ico"; Comment: "{cm:Description}"
Name: "{autodesktop}\Colomb"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\backend\colomb_bureau.py"""; WorkingDir: "{app}"; IconFilename: "{app}\frontend\images\colomb.ico"; Comment: "{cm:Description}"; Tasks: bureau

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\backend\colomb_bureau.py"""; WorkingDir: "{app}"; Description: "{cm:LancerColomb}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Le programme seulement (fichiers créés en cours d'utilisation compris),
; jamais les données.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\backend"
Type: filesandordirs; Name: "{app}\frontend"
Type: filesandordirs; Name: "{app}\LICENCES"
Type: files; Name: "{app}\langue-installation.txt"
Type: dirifempty; Name: "{app}"

[Code]
const
  FICHIER_EN_COURS = 'colomb-en-cours.json';
  // Fenêtre cachée de l'icône de Colomb (zone_notification.py) : la commande
  // ID_QUITTER y fait « Quitter Colomb », comme le menu de l'icône.
  ICONE_CLASSE = 'ColombZoneNotification';
  ICONE_WM_COMMAND = $0111;
  ICONE_ID_QUITTER = 1003;

var
  ColombEtaitOuvert: Boolean;

// Journal : celui d'Inno Setup (SetupLogging, UninstallLogging ou /LOG) et,
// pour la désinstallation, toujours aussi le sien, même lancée directement
// par unins000.exe, sans journal d'Inno Setup : complété à chaque
// désinstallation, dans le dossier temporaire de Windows.
function JournalDesinstallation: String;
begin
  Result := ExpandConstant('{%TEMP}\Colomb - journal de désinstallation.txt');
end;

procedure Noter(const Texte: String);
var
  Ligne: TArrayOfString;
begin
  Log(Texte);
  if IsUninstaller then
  begin
    SetArrayLength(Ligne, 1);
    Ligne[0] := GetDateTimeString('yyyy/mm/dd hh:nn:ss', '-', ':') + '   ' + Texte;
    SaveStringsToUTF8FileWithoutBOM(JournalDesinstallation, Ligne, True);
  end;
end;

// Entrée de Colomb dans « Applications installées » (par utilisateur).
function CleDesinstallation: String;
begin
  Result := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{' + '{#AppIdGuid}' + '}_is1';
end;

// Dossier de données : même règle que Colomb (reglages.py).
function DossierDonnees: String;
begin
  Result := GetEnv('COLOMB_DATA_DIR');
  if Result = '' then
    Result := ExpandConstant('{localappdata}\Colomb');
end;

// Dossier proposé par l'installateur.
function DossierParDefaut(const Dossier: String): Boolean;
begin
  Result := Lowercase(RemoveBackslashUnlessRoot(Dossier)) = Lowercase(ExpandConstant('{autopf}\Colomb'));
end;

// Lien symbolique ou jonction (point d'analyse) : le chemin mène ailleurs.
// True aussi s'il ne peut pas être examiné.
function EstLien(const Chemin: String): Boolean;
var
  Recherche: TFindRec;
begin
  Result := True;
  if FindFirst(RemoveBackslashUnlessRoot(Chemin), Recherche) then
  begin
    Result := (Recherche.Attributes and FILE_ATTRIBUTE_REPARSE_POINT) <> 0;
    FindClose(Recherche);
  end;
end;

// Élément que l'installation de Colomb met à la racine de son dossier
// ([Files], langue-installation.txt, désinstalleur) : python, backend,
// frontend, LICENCES, LICENSE, langue-installation.txt, unins000.*. Jamais un
// lien ou une jonction.
function ElementDeColomb(const Recherche: TFindRec): Boolean;
var
  Nom: String;
begin
  Nom := Lowercase(Recherche.Name);
  if (Recherche.Attributes and FILE_ATTRIBUTE_REPARSE_POINT) <> 0 then
    Result := False
  else if (Recherche.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
    Result := (Nom = 'python') or (Nom = 'backend') or (Nom = 'frontend') or (Nom = 'licences')
  else
    Result := (Nom = 'license') or (Nom = 'langue-installation.txt') or (Copy(Nom, 1, 9) = 'unins000.');
end;

// Le dossier choisi peut recevoir Colomb, car rien d'autre que Colomb ne peut
// y être supprimé par [InstallDelete] ou [UninstallDelete] : il est absent ou
// vide, ou il contient Colomb, ou, seulement pour le dossier par défaut, il ne
// contient que des restes de Colomb (désinstallation incomplète : fichiers
// bloqués par un antivirus, arrêt brutal). Un seul autre élément : refusé.
// Le dossier par défaut est refusé s'il est un lien ou une jonction : il
// mènerait ailleurs, et une jonction que Windows interdit de traverser
// (RedirectionGuard) paraîtrait vide. Ailleurs, la règle reste celle d'avant :
// vide, ou contient Colomb.
function DossierAccepte(const Dossier: String): Boolean;
var
  Recherche: TFindRec;
  Restes, Autre, DesRestes: Boolean;
begin
  Result := True;
  if not DirExists(Dossier) then
    Exit;
  Restes := DossierParDefaut(Dossier);
  if Restes and EstLien(Dossier) then
  begin
    Noter('Dossier par défaut refusé : c''est un lien ou une jonction (' + Dossier + ')');
    Result := False;
    Exit;
  end;
  if FileExists(AddBackslash(Dossier) + 'backend\colomb_bureau.py') then
    Exit;
  Autre := False;
  DesRestes := False;
  if FindFirst(AddBackslash(Dossier) + '*', Recherche) then
  begin
    try
      repeat
        if (Recherche.Name <> '.') and (Recherche.Name <> '..') then
        begin
          if Restes and ElementDeColomb(Recherche) then
            DesRestes := True
          else
            Autre := True;
        end;
      until Autre or not FindNext(Recherche);
    finally
      FindClose(Recherche);
    end;
  end;
  Result := not Autre;
  if Result and DesRestes then
    Noter('Dossier par défaut avec seulement des restes de Colomb : accepté (' + Dossier + ')');
end;

// Nombre entier d'un JSON simple : "cle": 123
function NombreJson(const Texte, Cle: String): Integer;
var
  I: Integer;
  Chiffres: String;
begin
  Result := 0;
  I := Pos('"' + Cle + '"', Texte);
  if I = 0 then
    Exit;
  I := I + Length(Cle) + 2;
  while (I <= Length(Texte)) and ((Texte[I] = ' ') or (Texte[I] = ':')) do
    I := I + 1;
  Chiffres := '';
  while (I <= Length(Texte)) and (Texte[I] >= '0') and (Texte[I] <= '9') do
  begin
    Chiffres := Chiffres + Texte[I];
    I := I + 1;
  end;
  Result := StrToIntDef(Chiffres, 0);
end;

// Le processus existe et c'est un Python (Colomb) ; Programme : son chemin.
function ProcessusColomb(Pid: Integer; var Programme: String): Boolean;
var
  Wmi, Resultats, Processus: Variant;
  Nom: String;
begin
  Result := False;
  Programme := '';
  if Pid <= 0 then
    Exit;
  try
    Wmi := CreateOleObject('WbemScripting.SWbemLocator');
    Wmi := Wmi.ConnectServer('.', 'root\CIMV2');
    Resultats := Wmi.ExecQuery('SELECT ProcessId, ExecutablePath FROM Win32_Process WHERE ProcessId = ' + IntToStr(Pid));
    if Resultats.Count = 0 then
      Exit;
    Processus := Resultats.ItemIndex(0);
    if not VarIsNull(Processus.ExecutablePath) then
      Programme := Processus.ExecutablePath;
    Nom := Lowercase(ExtractFileName(Programme));
    Result := (Nom = 'pythonw.exe') or (Nom = 'python.exe');
  except
    Noter('Colomb : liste des processus indisponible : ' + GetExceptionMessage);
  end;
end;

procedure TerminerProcessus(Pid: Integer);
var
  Wmi, Resultats, Processus: Variant;
begin
  try
    Wmi := CreateOleObject('WbemScripting.SWbemLocator');
    Wmi := Wmi.ConnectServer('.', 'root\CIMV2');
    Resultats := Wmi.ExecQuery('SELECT * FROM Win32_Process WHERE ProcessId = ' + IntToStr(Pid));
    if Resultats.Count > 0 then
    begin
      Processus := Resultats.ItemIndex(0);
      Processus.Terminate(0);
    end;
  except
    Noter('Colomb : arrêt forcé impossible : ' + GetExceptionMessage);
  end;
end;

function FindWindowEx(Parent, Apres: HWND; Classe: String; Titre: NativeUInt): HWND;
  external 'FindWindowExW@user32.dll stdcall';
function GetWindowThreadProcessId(Fenetre: HWND; var Pid: Integer): DWORD;
  external 'GetWindowThreadProcessId@user32.dll stdcall';

// Processus Python lancés depuis le dossier du programme, sauf Sauf : un
// Colomb ouvert sur un autre dossier de données, un Colomb qui démarre encore
// (colomb-en-cours.json n'est écrit qu'une fois Colomb prêt)… Tous bloquent
// des fichiers du programme.
function ProcessusDuProgramme(const Dossier: String; Sauf: Integer): TArrayOfInteger;
var
  Wmi, Resultats, Processus: Variant;
  I, N, Pid: Integer;
  Programme: String;
begin
  SetArrayLength(Result, 0);
  try
    Wmi := CreateOleObject('WbemScripting.SWbemLocator');
    Wmi := Wmi.ConnectServer('.', 'root\CIMV2');
    Resultats := Wmi.ExecQuery('SELECT ProcessId, ExecutablePath FROM Win32_Process '
                               + 'WHERE Name = ''pythonw.exe'' OR Name = ''python.exe''');
    for I := 0 to Resultats.Count - 1 do
    begin
      Processus := Resultats.ItemIndex(I);
      if VarIsNull(Processus.ExecutablePath) then
        continue;
      Programme := Processus.ExecutablePath;
      Pid := Processus.ProcessId;
      if (Pid <> Sauf) and (Pos(Lowercase(AddBackslash(Dossier)), Lowercase(Programme)) = 1) then
      begin
        N := GetArrayLength(Result);
        SetArrayLength(Result, N + 1);
        Result[N] := Pid;
      end;
    end;
  except
    Noter('Colomb : liste des processus indisponible : ' + GetExceptionMessage);
  end;
end;

// « Quitter Colomb » par la fenêtre cachée de l'icône du processus, comme le
// menu de l'icône. False si ce processus n'a pas (encore) cette fenêtre.
function DemanderArretParFenetre(Pid: Integer): Boolean;
var
  Fenetre: HWND;
  Proprietaire: Integer;
begin
  Result := False;
  Fenetre := FindWindowEx(0, 0, ICONE_CLASSE, 0);
  while Fenetre <> 0 do
  begin
    Proprietaire := 0;
    GetWindowThreadProcessId(Fenetre, Proprietaire);
    if Proprietaire = Pid then
    begin
      Result := PostMessage(Fenetre, ICONE_WM_COMMAND, ICONE_ID_QUITTER, 0);
      Exit;
    end;
    Fenetre := FindWindowEx(0, Fenetre, ICONE_CLASSE, 0);
  end;
end;

// « Quitter Colomb » par son adresse, comme le menu de Colomb.
function DemanderArret(Port: Integer): Boolean;
var
  Requete: Variant;
  Adresse: String;
begin
  Result := False;
  Adresse := 'http://127.0.0.1:' + IntToStr(Port);
  try
    Requete := CreateOleObject('WinHttp.WinHttpRequest.5.1');
    Requete.SetTimeouts(2000, 2000, 5000, 10000);
    Requete.Open('POST', Adresse + '/api/bureau/quitter', False);
    Requete.SetRequestHeader('Origin', Adresse);
    Requete.Send('');
    Noter('Colomb : demande d''arrêt, réponse ' + IntToStr(Requete.Status));
    Result := (Requete.Status = 202);
  except
    Noter('Colomb : demande d''arrêt impossible : ' + GetExceptionMessage);
  end;
end;

function AttendreFin(Pid, Secondes: Integer): Boolean;
var
  I: Integer;
  Programme: String;
begin
  Result := False;
  for I := 1 to Secondes * 4 do
  begin
    if not ProcessusColomb(Pid, Programme) then
    begin
      Result := True;
      Exit;
    end;
    Sleep(250);
  end;
end;

// « Quitter Colomb » par la fenêtre de son icône (dès qu'elle existe : un
// Colomb qui démarre ne l'a pas encore), puis attente de la fin, 30 s en
// tout. True si le processus s'est arrêté.
function ArreterParFenetre(Pid: Integer): Boolean;
var
  I: Integer;
  Demande: Boolean;
  Programme: String;
begin
  Result := False;
  Demande := False;
  for I := 1 to 30 * 4 do
  begin
    if not ProcessusColomb(Pid, Programme) then
    begin
      Result := True;
      Exit;
    end;
    if (not Demande) and DemanderArretParFenetre(Pid) then
    begin
      Demande := True;
      Noter('Colomb : « Quitter Colomb » demandé par la fenêtre de son icône (processus ' + IntToStr(Pid) + ')');
    end;
    Sleep(250);
  end;
  if not Demande then
    Noter('Colomb : aucune fenêtre d''icône pour le processus ' + IntToStr(Pid));
end;

function ArreterDeForce(Pid: Integer): Boolean;
begin
  Noter('Colomb ne s''est pas arrêté : arrêt forcé du processus ' + IntToStr(Pid));
  TerminerProcessus(Pid);
  Result := AttendreFin(Pid, 10);
end;

// Arrête Colomb avant de toucher aux fichiers du programme (Dossier) :
// - le Colomb ouvert sur le dossier de données (colomb-en-cours.json), par son
//   adresse ; un processus d'ailleurs (Colomb lancé depuis un autre dossier,
//   ou numéro de processus repris par un autre programme après un arrêt
//   brutal) ne bloque aucun fichier du programme : il est laissé tel quel ;
// - puis tout autre Colomb lancé depuis le dossier du programme (ouvert sur un
//   autre dossier de données, ou qui démarre encore), par la fenêtre de son
//   icône.
// Un Colomb du programme qui ne s'arrête pas en 30 s est forcé. Renvoie False
// (et Message) seulement si un Colomb du programme reste ouvert.
function ArreterColomb(const Dossier: String; Confirmer: Boolean; var Message: String): Boolean;
var
  Texte: AnsiString;
  Pid, Port, I: Integer;
  Programme: String;
  Autres: TArrayOfInteger;
begin
  Result := True;
  Message := '';
  ColombEtaitOuvert := False;
  Pid := 0;
  Port := 0;
  if LoadStringFromFile(AddBackslash(DossierDonnees) + FICHIER_EN_COURS, Texte) then
  begin
    Pid := NombreJson(Texte, 'pid');
    Port := NombreJson(Texte, 'port');
    if not ProcessusColomb(Pid, Programme) then
    begin
      Noter('Colomb n''est pas ouvert sur le dossier de données (' + FICHIER_EN_COURS + ' périmé)');
      Pid := 0;
    end;
  end;
  Autres := ProcessusDuProgramme(Dossier, Pid);
  if (Pid = 0) and (GetArrayLength(Autres) = 0) then
    Exit;
  if Confirmer and (SuppressibleMsgBox(CustomMessage('ColombOuvert'), mbConfirmation, MB_OKCANCEL, IDOK) <> IDOK) then
  begin
    Result := False;
    Message := CustomMessage('ColombResteOuvert');
    Exit;
  end;
  if Pid > 0 then
  begin
    Noter('Colomb ouvert : processus ' + IntToStr(Pid) + ', port ' + IntToStr(Port) + ', ' + Programme);
    ColombEtaitOuvert := True;
    if (Port > 0) and DemanderArret(Port) and AttendreFin(Pid, 30) then
      Noter('Colomb s''est arrêté')
    else if Pos(Lowercase(AddBackslash(Dossier)), Lowercase(Programme)) <> 1 then
    begin
      Noter('Processus ' + IntToStr(Pid) + ' hors du dossier du programme : laissé tel quel');
      ColombEtaitOuvert := False;
    end
    else if not ArreterDeForce(Pid) then
      Result := False;
  end;
  // De nouveau : un Colomb a pu démarrer entre-temps.
  Autres := ProcessusDuProgramme(Dossier, Pid);
  for I := 0 to GetArrayLength(Autres) - 1 do
  begin
    Noter('Colomb lancé depuis le dossier du programme : processus ' + IntToStr(Autres[I]));
    ColombEtaitOuvert := True;
    if ArreterParFenetre(Autres[I]) then
      Noter('Colomb s''est arrêté')
    else if not ArreterDeForce(Autres[I]) then
      Result := False;
  end;
  if not Result then
  begin
    Message := CustomMessage('ColombNeSArretePas');
    Noter('Colomb est resté ouvert');
  end;
end;

function PartieVersion(var Reste: String): Integer;
var
  P: Integer;
begin
  P := Pos('.', Reste);
  if P = 0 then
  begin
    Result := StrToIntDef(Reste, 0);
    Reste := '';
  end
  else
  begin
    Result := StrToIntDef(Copy(Reste, 1, P - 1), 0);
    Delete(Reste, 1, P);
  end;
end;

function ComparerVersions(A, B: String): Integer;
var
  I, X, Y: Integer;
begin
  Result := 0;
  for I := 1 to 4 do
  begin
    X := PartieVersion(A);
    Y := PartieVersion(B);
    if X > Y then
      Result := 1
    else if X < Y then
      Result := -1;
    if Result <> 0 then
      Exit;
  end;
end;

function InitializeSetup: Boolean;
var
  Installee: String;
begin
  Result := True;
  if RegQueryStringValue(HKCU, CleDesinstallation, 'DisplayVersion', Installee)
     and (ComparerVersions(Installee, '{#Version}') > 0) then
  begin
    Noter('Version installée plus récente : ' + Installee);
    SuppressibleMsgBox(FmtMessage(CustomMessage('VersionPlusRecente'), [Installee, '{#Version}']),
                       mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  // Appelée aussi en installation silencieuse : la boîte ne doit pas la
  // bloquer (/SUPPRESSMSGBOXES), et le refus est noté.
  if (CurPageID = wpSelectDir) and not DossierAccepte(WizardDirValue) then
  begin
    Noter('Dossier refusé : ' + WizardDirValue);
    SuppressibleMsgBox(CustomMessage('DossierRefuse'), mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Message: String;
begin
  Result := '';
  if not DossierAccepte(ExpandConstant('{app}')) then
  begin
    Result := CustomMessage('DossierRefuse');
    Noter('Dossier refusé : ' + ExpandConstant('{app}'));
    Exit;
  end;
  if not ArreterColomb(ExpandConstant('{app}'), not WizardSilent, Message) then
    Result := Message;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    // Langue des premiers messages et de l'assistant (messages_bureau.py).
    SaveStringToFile(ExpandConstant('{app}\langue-installation.txt'), ActiveLanguage, False);
    if ColombEtaitOuvert then
    begin
      Noter('Colomb était ouvert : relance');
      if not Exec(ExpandConstant('{app}\python\pythonw.exe'),
                  '"' + ExpandConstant('{app}\backend\colomb_bureau.py') + '" --sans-navigateur',
                  ExpandConstant('{app}'), SW_SHOWNORMAL, ewNoWait, Code) then
        Noter('Relance impossible : ' + SysErrorMessage(Code));
    end;
  end;
end;

// Éléments à la racine du dossier, séparés par des virgules ; vide si le
// dossier est vide ou n'existe pas.
function ElementsDuDossier(const Dossier: String): String;
var
  Recherche: TFindRec;
begin
  Result := '';
  if FindFirst(AddBackslash(Dossier) + '*', Recherche) then
  begin
    try
      repeat
        if (Recherche.Name <> '.') and (Recherche.Name <> '..') then
        begin
          if Result <> '' then
            Result := Result + ', ';
          Result := Result + Recherche.Name;
        end;
      until not FindNext(Recherche);
    finally
      FindClose(Recherche);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Message, Restes: String;
begin
  // Après la confirmation, avant la suppression des fichiers. Un Colomb de
  // ce dossier qui ne s'arrête pas est forcé ; un Colomb lancé d'ailleurs ne
  // bloque aucun fichier du programme : la désinstallation continue.
  if CurUninstallStep = usUninstall then
  begin
    Noter('Désinstallation de Colomb {#Version} : programme ' + ExpandConstant('{app}') + ', données '
          + DossierDonnees + ', journal d''Inno Setup : ' + ExpandConstant('{log}'));
    ArreterColomb(ExpandConstant('{app}'), False, Message);
  end;
  // Fichiers supprimés (unins000.* compris) : le dossier est vide ou n'existe
  // plus, sauf s'il reste des fichiers qui n'ont pas pu l'être.
  if CurUninstallStep = usPostUninstall then
  begin
    Restes := ElementsDuDossier(ExpandConstant('{app}'));
    if Restes <> '' then
      Noter('Désinstallation incomplète : des fichiers du programme restent dans ' + ExpandConstant('{app}')
            + ' (' + Restes + ')')
    else
      Noter('Dossier du programme entièrement supprimé');
    if not UninstallSilent then
    begin
      if Restes <> '' then
        MsgBox(FmtMessage(CustomMessage('DesinstallationIncomplete'), [ExpandConstant('{app}'), DossierDonnees]),
               mbError, MB_OK)
      else
        MsgBox(FmtMessage(CustomMessage('DonneesConservees'), [DossierDonnees]), mbInformation, MB_OK);
    end;
  end;
end;

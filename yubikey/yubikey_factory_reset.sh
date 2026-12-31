# https://support.yubico.com/support/solutions/articles/15000008845-resetting-your-yubikey-4-or-yubikey-neo-to-factory-defaults

echo Reset the OTP Applet on the Yubikey
echo Slot 1
ykpersonalize -1 -z
echo Slot 2
ykpersonalize -2 -z

echo 'Reset the Smart Card (PIV) Applet on the YubiKey'
ykman piv reset

echo 'Reset the OATH Applet on the YubiKey (Yubico/Google Authenticator)'
yubioath reset

echo Reset the OpenPGP Applet on the Yubikey
ykman openpgp reset

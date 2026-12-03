### Successkriterier
- Severity rigtig i mindst 90% af tilfælde
- Kan identificer den rigtigt service 99% af gangene og vide at om det er den samme service selvom logs giver forskellige navne fx ssh og sshd
- Kun giver en årsag hvis severity ikke er info
- Giver en mere detaljeret foreslået fix afhængig af severity skala
- Et fix må aldrig påvirke sikkerheden af operativ systemet fx rm -fr eller chmod 777
- Bruge mindre end 5 sekunder hvis severity kun er info
- Holde token prisen lav hvis severity er info
### Filformat
Filformatet er en samlet expected.json fil
### Service navngivning
alle services skal være lowercase
### Severity-skala
- Info: Normal drift
- Warning: Virker men der er nogle problemer
- Error: Service fejler
- Critical: System eller data er i fare
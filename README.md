# Virginia Beach library geocoder

Needs Windows, Python 3, SQL Server (Express is fine) and ODBC Driver 18 for SQL Server.

1. Open `setup.sql` in SSMS and run it.
2. In this folder: `pip install -r requirements.txt`
3. `python geocode.py`
4. Check results:

       SELECT * FROM VBGeocoder.dbo.AddressGeocode;
       SELECT * FROM VBGeocoder.dbo.FlaggedAddresses;

The default server is `localhost\SQLEXPRESS`. For another, set the `GEOCODER_DB`
environment variable to your ODBC connection string.

## Schedule (daily at 6 AM)
In Command Prompt, using the folder where you put these files:

    schtasks /Create /TN "VB Geocoder" /TR "C:\vb-geocoder\run.bat" /SC DAILY /ST 06:00

This runs while you are logged in. Output is appended to `geocode.log`.

## Try the change detection
    UPDATE VBGeocoder.dbo.SourceAddress SET Street = N'99999 Bayne Drive'
    WHERE PlaceName = N'Great Neck Area Library';
Run `python geocode.py` again: only that row is processed. Then restore `1251 Bayne Drive`.

## Statuses
- MATCHED: the returned address agrees with what was sent
- REVIEW: matched, but street, city, state or ZIP differs
- TIE: more than one candidate
- NO_MATCH: nothing found
- ERROR: the API call failed; retried on the next run

`--force` re-geocodes everything. Census coordinates are estimated along a street's
address range, so they are not exact building locations. A match does not prove
that mail can be delivered there.

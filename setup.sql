-- Run once in SSMS. Safe to re-run.
IF DB_ID('VBGeocoder') IS NULL CREATE DATABASE VBGeocoder;
GO
USE VBGeocoder;
GO
IF OBJECT_ID('dbo.SourceAddress') IS NULL
CREATE TABLE dbo.SourceAddress (
    AddressId INT IDENTITY(1,1) PRIMARY KEY,
    PlaceName NVARCHAR(100) NOT NULL UNIQUE,
    Street    NVARCHAR(100) NOT NULL,
    City      NVARCHAR(60)  NOT NULL,
    State     CHAR(2)       NOT NULL,
    Zip       VARCHAR(10)   NOT NULL
);
GO
IF OBJECT_ID('dbo.AddressGeocode') IS NULL
CREATE TABLE dbo.AddressGeocode (
    AddressId      INT PRIMARY KEY REFERENCES dbo.SourceAddress(AddressId),
    AddressHash    CHAR(64)      NOT NULL,   -- detects changed addresses
    Status         VARCHAR(10)   NOT NULL
        CHECK (Status IN ('MATCHED','REVIEW','TIE','NO_MATCH','ERROR')),
    Latitude       DECIMAL(9,6)  NULL,
    Longitude      DECIMAL(9,6)  NULL,
    MatchedAddress NVARCHAR(200) NULL,
    FlagReason     NVARCHAR(400) NULL,
    GeocodedAtUtc  DATETIME2(0)  NOT NULL DEFAULT SYSUTCDATETIME()
);
GO
CREATE OR ALTER VIEW dbo.FlaggedAddresses AS
SELECT s.AddressId, s.PlaceName, s.Street, s.City, s.State, s.Zip,
       g.Status, g.FlagReason, g.MatchedAddress, g.GeocodedAtUtc
FROM dbo.SourceAddress s
JOIN dbo.AddressGeocode g ON g.AddressId = s.AddressId
WHERE g.Status <> 'MATCHED';
GO
-- Addresses from libraries.virginiabeach.gov/visit/location-hours
INSERT INTO dbo.SourceAddress (PlaceName, Street, City, State, Zip)
SELECT v.PlaceName, v.Street, 'Virginia Beach', 'VA', v.Zip
FROM (VALUES
 (N'Bayside Area Library',                 N'936 Independence Boulevard',   '23455'),
 (N'Great Neck Area Library',              N'1251 Bayne Drive',             '23454'),
 (N'TCC / City Joint-Use Library',         N'1700 College Crescent',        '23453'),
 (N'Kempsville Area Library',              N'832 Kempsville Road',          '23464'),
 (N'Meyera E. Oberndorf Central Library',  N'4100 Virginia Beach Boulevard','23452'),
 (N'Oceanfront Area Library',              N'700 Virginia Beach Boulevard', '23451'),
 (N'Princess Anne Area Library',           N'1444 Nimmo Parkway',           '23456'),
 (N'Pungo-Blackwater Library',             N'916 Princess Anne Road',       '23457'),
 (N'Wahab Public Law Library',             N'2425 Nimmo Parkway',           '23456'),
 (N'Windsor Woods Area Library',           N'3612 South Plaza Trail',       '23452')
) v(PlaceName, Street, Zip)
WHERE NOT EXISTS (SELECT 1 FROM dbo.SourceAddress s WHERE s.PlaceName = v.PlaceName);
GO

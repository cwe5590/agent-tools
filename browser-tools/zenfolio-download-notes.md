# Zenfolio Image Download Analysis

## Site Structure

The Flourish by Bree photography site (flourishbybree.com) uses Zenfolio for hosting. The gallery at `https://www.flourishbybree.com/p268165273` contains 122 images.

## Image URL Pattern

Images are served from Zenfolio's CDN with the following URL structure:

```
https://zenfolio-classic.creatorcdn.com/cdn2/pub/\{gallery_id\}/0/null/m/\{image_hash\}/s/v-10/p\{photo_id\}-\{size\}.jpg\?\{auth_params\}
```

### Key Components:

- **Gallery ID**: `ix_zyq9r7v0c`
- **Image hash**: Unique identifier for each photo (e.g., `pfxqksovnoasgpmbjrhw`)
- **Photo ID**: Numeric identifier (e.g., `p1007728222`)
- **Size parameter**: `-1` through `-6` (higher = larger/better quality)
- **Auth params**: Token-based authentication with expiry

## Available Quality Levels

Testing on the first image revealed:

| Size | Dimensions | File Size | Status |
|------|------------|-----------|--------|
| -3   | 640x427    | ~150KB    | ✓ Works (default viewer) |
| -4   | 800x534    | 441KB     | ✓ Works |
| -5   | 1100x734   | 726KB     | ✓ Works |
| -6   | 1440x960   | 1.1MB     | ✓ Works |
| -7   | ?          | ?         | ✗ Forbidden (403) |

**Size 6 (1440x960) is the highest quality available without authentication.**

The page metadata claims originals are 1920x1280 @ 3.18MB, but accessing those requires additional permissions.

## Download Strategy

For each image:
1. Navigate to the image page (e.g., `/p268165273/h3c10b65e#h3c10b65e`)
2. Extract the background-image URL from element `#_aas-view1-img`
3. Parse the URL to get the image hash, photo ID, and auth tokens
4. Replace size parameter from `-3` to `-6`
5. Download using the modified URL

## Example

Original viewer URL:
```
.../pfxqksovnoasgpmbjrhw/s/v-10/p1007728222-3.jpg?...
```

Highest quality URL:
```
.../pfxqksovnoasgpmbjrhw/s/v-10/p1007728222-6.jpg?...
```

## Implementation Notes

- Auth tokens in URL have expiration (exp=1765151999 ≈ June 2026)
- All images share same auth parameters for the gallery
- Must maintain auth params when changing size parameter
- Images are lazy-loaded as background-image CSS properties

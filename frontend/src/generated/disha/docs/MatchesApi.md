# MatchesApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**getAllPlayersIntelligenceApiPlayersGet**](MatchesApi.md#getallplayersintelligenceapiplayersget) | **GET** /api/players | Get All Players Intelligence |
| [**getAllVenuePitchIntelligenceApiVenuesGet**](MatchesApi.md#getallvenuepitchintelligenceapivenuesget) | **GET** /api/venues | Get All Venue Pitch Intelligence |
| [**getCricsheetMatchesApiCricsheetMatchesGet**](MatchesApi.md#getcricsheetmatchesapicricsheetmatchesget) | **GET** /api/cricsheet/matches | Get Cricsheet Matches |
| [**getCurrentMatchApiMatchCurrentGet**](MatchesApi.md#getcurrentmatchapimatchcurrentget) | **GET** /api/match/current | Get Current Match |
| [**getDailySyncedMatchesApiSyncDailyMatchesGet**](MatchesApi.md#getdailysyncedmatchesapisyncdailymatchesget) | **GET** /api/sync/daily-matches | Get Daily Synced Matches |
| [**getDuckdbDeliveriesApiDuckdbDeliveriesGet**](MatchesApi.md#getduckdbdeliveriesapiduckdbdeliveriesget) | **GET** /api/duckdb/deliveries | Get Duckdb Deliveries |
| [**getFullStateApiStateGet**](MatchesApi.md#getfullstateapistateget) | **GET** /api/state | Get Full State |
| [**getLiveMatchesApiLiveMatchesGet**](MatchesApi.md#getlivematchesapilivematchesget) | **GET** /api/live/matches | Get Live Matches |
| [**getLiveTossFeedApiLiveTossFeedGet**](MatchesApi.md#getlivetossfeedapilivetossfeedget) | **GET** /api/live/toss-feed | Get Live Toss Feed |
| [**getMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGet**](MatchesApi.md#getmatchcommentaryandscorecardapisyncmatchcommentarymatchidget) | **GET** /api/sync/match-commentary/{match_id} | Get Match Commentary And Scorecard |
| [**getMatchesCatalogApiCatalogGet**](MatchesApi.md#getmatchescatalogapicatalogget) | **GET** /api/catalog | Get Matches Catalog |
| [**getMatchesCatalogApiMatchesGet**](MatchesApi.md#getmatchescatalogapimatchesget) | **GET** /api/matches | Get Matches Catalog |
| [**getOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGet**](MatchesApi.md#getoriginalcricsheetscorecardapicricsheetscorecardmatchidget) | **GET** /api/cricsheet/scorecard/{match_id} | Get Original Cricsheet Scorecard |
| [**getSeriesFixturesApiSeriesFixturesGet**](MatchesApi.md#getseriesfixturesapiseriesfixturesget) | **GET** /api/series/fixtures | Get Series Fixtures |
| [**getSingleVenuePitchIntelligenceApiVenuesVenueQueryGet**](MatchesApi.md#getsinglevenuepitchintelligenceapivenuesvenuequeryget) | **GET** /api/venues/{venue_query} | Get Single Venue Pitch Intelligence |
| [**getUnifiedLiveMatchApiHubUnifiedMatchGet**](MatchesApi.md#getunifiedlivematchapihubunifiedmatchget) | **GET** /api/hub/unified-match | Get Unified Live Match |
| [**getVenuePlayerStatsApiVenuePlayerStatsGet**](MatchesApi.md#getvenueplayerstatsapivenueplayerstatsget) | **GET** /api/venue/player-stats | Get Venue Player Stats |
| [**ingestMatchEndpointApiMatchIngestPost**](MatchesApi.md#ingestmatchendpointapimatchingestpost) | **POST** /api/match/ingest | Ingest Match Endpoint |
| [**loadCricsheetMatchEndpointApiCricsheetLoadMatchIdPost**](MatchesApi.md#loadcricsheetmatchendpointapicricsheetloadmatchidpost) | **POST** /api/cricsheet/load/{match_id} | Load Cricsheet Match Endpoint |
| [**loadLiveMatchEndpointApiLiveLoadMatchIdPost**](MatchesApi.md#loadlivematchendpointapiliveloadmatchidpost) | **POST** /api/live/load/{match_id} | Load Live Match Endpoint |
| [**resolvePlayerIdentityApiPlayerResolveGet**](MatchesApi.md#resolveplayeridentityapiplayerresolveget) | **GET** /api/player/resolve | Resolve Player Identity |



## getAllPlayersIntelligenceApiPlayersGet

> any getAllPlayersIntelligenceApiPlayersGet(matchId)

Get All Players Intelligence

Retrieves all verified players across the fixture with hierarchical projections.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetAllPlayersIntelligenceApiPlayersGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetAllPlayersIntelligenceApiPlayersGetRequest;

  try {
    const data = await api.getAllPlayersIntelligenceApiPlayersGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getAllVenuePitchIntelligenceApiVenuesGet

> any getAllVenuePitchIntelligenceApiVenuesGet()

Get All Venue Pitch Intelligence

Returns detailed pitch, soil physics, boundary geometry, par scores, and player records across venues.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetAllVenuePitchIntelligenceApiVenuesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getAllVenuePitchIntelligenceApiVenuesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getCricsheetMatchesApiCricsheetMatchesGet

> any getCricsheetMatchesApiCricsheetMatchesGet()

Get Cricsheet Matches

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetCricsheetMatchesApiCricsheetMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getCricsheetMatchesApiCricsheetMatchesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getCurrentMatchApiMatchCurrentGet

> any getCurrentMatchApiMatchCurrentGet(matchId)

Get Current Match

Return connected fixture metadata without inventing missing venue observations.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetCurrentMatchApiMatchCurrentGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetCurrentMatchApiMatchCurrentGetRequest;

  try {
    const data = await api.getCurrentMatchApiMatchCurrentGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getDailySyncedMatchesApiSyncDailyMatchesGet

> any getDailySyncedMatchesApiSyncDailyMatchesGet(forceRefresh)

Get Daily Synced Matches

Discovers and synchronizes all live, upcoming, and completed matches across all formats.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetDailySyncedMatchesApiSyncDailyMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // boolean (optional)
    forceRefresh: true,
  } satisfies GetDailySyncedMatchesApiSyncDailyMatchesGetRequest;

  try {
    const data = await api.getDailySyncedMatchesApiSyncDailyMatchesGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **forceRefresh** | `boolean` |  | [Optional] [Defaults to `false`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getDuckdbDeliveriesApiDuckdbDeliveriesGet

> any getDuckdbDeliveriesApiDuckdbDeliveriesGet(limit, phase, batter, bowler, matchId)

Get Duckdb Deliveries

Returns real ball-by-ball records from the DuckDB columnar engine filtered by match_id, phase, and player.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetDuckdbDeliveriesApiDuckdbDeliveriesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // number (optional)
    limit: 56,
    // string (optional)
    phase: phase_example,
    // string (optional)
    batter: batter_example,
    // string (optional)
    bowler: bowler_example,
    // string (optional)
    matchId: matchId_example,
  } satisfies GetDuckdbDeliveriesApiDuckdbDeliveriesGetRequest;

  try {
    const data = await api.getDuckdbDeliveriesApiDuckdbDeliveriesGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **limit** | `number` |  | [Optional] [Defaults to `100`] |
| **phase** | `string` |  | [Optional] [Defaults to `&#39;ALL&#39;`] |
| **batter** | `string` |  | [Optional] [Defaults to `&#39;&#39;`] |
| **bowler** | `string` |  | [Optional] [Defaults to `&#39;&#39;`] |
| **matchId** | `string` |  | [Optional] [Defaults to `&#39;&#39;`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getFullStateApiStateGet

> any getFullStateApiStateGet(matchId, overs, forceRefresh)

Get Full State

Selected fixture with overs-dependent heuristic projections and constrained lineups.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetFullStateApiStateGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
    // number (optional)
    overs: 56,
    // boolean (optional)
    forceRefresh: true,
  } satisfies GetFullStateApiStateGetRequest;

  try {
    const data = await api.getFullStateApiStateGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |
| **overs** | `number` |  | [Optional] [Defaults to `20`] |
| **forceRefresh** | `boolean` |  | [Optional] [Defaults to `false`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getLiveMatchesApiLiveMatchesGet

> any getLiveMatchesApiLiveMatchesGet()

Get Live Matches

Provider match references are not attested playing XIs.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetLiveMatchesApiLiveMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getLiveMatchesApiLiveMatchesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getLiveTossFeedApiLiveTossFeedGet

> any getLiveTossFeedApiLiveTossFeedGet(matchId)

Get Live Toss Feed

Returns manually attested toss fields for the selected connected fixture.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetLiveTossFeedApiLiveTossFeedGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetLiveTossFeedApiLiveTossFeedGetRequest;

  try {
    const data = await api.getLiveTossFeedApiLiveTossFeedGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGet

> any getMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGet(matchId, authorization)

Get Match Commentary And Scorecard

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies GetMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGetRequest;

  try {
    const data = await api.getMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getMatchesCatalogApiCatalogGet

> any getMatchesCatalogApiCatalogGet()

Get Matches Catalog

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetMatchesCatalogApiCatalogGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getMatchesCatalogApiCatalogGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getMatchesCatalogApiMatchesGet

> any getMatchesCatalogApiMatchesGet()

Get Matches Catalog

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetMatchesCatalogApiMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getMatchesCatalogApiMatchesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGet

> any getOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGet(matchId)

Get Original Cricsheet Scorecard

Serve original historical observations without inventing fantasy metadata.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGetRequest;

  try {
    const data = await api.getOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getSeriesFixturesApiSeriesFixturesGet

> any getSeriesFixturesApiSeriesFixturesGet()

Get Series Fixtures

Returns all unique fixtures in the bilateral series with real venue and match metadata.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetSeriesFixturesApiSeriesFixturesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  try {
    const data = await api.getSeriesFixturesApiSeriesFixturesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getSingleVenuePitchIntelligenceApiVenuesVenueQueryGet

> any getSingleVenuePitchIntelligenceApiVenuesVenueQueryGet(venueQuery)

Get Single Venue Pitch Intelligence

Queries detailed pitch intelligence for a specific venue.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetSingleVenuePitchIntelligenceApiVenuesVenueQueryGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    venueQuery: venueQuery_example,
  } satisfies GetSingleVenuePitchIntelligenceApiVenuesVenueQueryGetRequest;

  try {
    const data = await api.getSingleVenuePitchIntelligenceApiVenuesVenueQueryGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **venueQuery** | `string` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getUnifiedLiveMatchApiHubUnifiedMatchGet

> any getUnifiedLiveMatchApiHubUnifiedMatchGet(matchId, authorization)

Get Unified Live Match

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetUnifiedLiveMatchApiHubUnifiedMatchGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies GetUnifiedLiveMatchApiHubUnifiedMatchGetRequest;

  try {
    const data = await api.getUnifiedLiveMatchApiHubUnifiedMatchGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## getVenuePlayerStatsApiVenuePlayerStatsGet

> any getVenuePlayerStatsApiVenuePlayerStatsGet(venue)

Get Venue Player Stats

Returns verified historical player statistics at the specified venue from DuckDB.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { GetVenuePlayerStatsApiVenuePlayerStatsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    venue: venue_example,
  } satisfies GetVenuePlayerStatsApiVenuePlayerStatsGetRequest;

  try {
    const data = await api.getVenuePlayerStatsApiVenuePlayerStatsGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **venue** | `string` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## ingestMatchEndpointApiMatchIngestPost

> any ingestMatchEndpointApiMatchIngestPost(requestBody, authorization)

Ingest Match Endpoint

Dynamically ingests ANY new match or custom playing XIs.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { IngestMatchEndpointApiMatchIngestPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // { [key: string]: any | null; }
    requestBody: Object,
    // string (optional)
    authorization: authorization_example,
  } satisfies IngestMatchEndpointApiMatchIngestPostRequest;

  try {
    const data = await api.ingestMatchEndpointApiMatchIngestPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **requestBody** | `{ [key: string]: any | null; }` |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## loadCricsheetMatchEndpointApiCricsheetLoadMatchIdPost

> any loadCricsheetMatchEndpointApiCricsheetLoadMatchIdPost(matchId, authorization)

Load Cricsheet Match Endpoint

Archive scorecards are evidence, not a source of fantasy credits or roles.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { LoadCricsheetMatchEndpointApiCricsheetLoadMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies LoadCricsheetMatchEndpointApiCricsheetLoadMatchIdPostRequest;

  try {
    const data = await api.loadCricsheetMatchEndpointApiCricsheetLoadMatchIdPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## loadLiveMatchEndpointApiLiveLoadMatchIdPost

> any loadLiveMatchEndpointApiLiveLoadMatchIdPost(matchId, authorization)

Load Live Match Endpoint

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { LoadLiveMatchEndpointApiLiveLoadMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies LoadLiveMatchEndpointApiLiveLoadMatchIdPostRequest;

  try {
    const data = await api.loadLiveMatchEndpointApiLiveLoadMatchIdPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## resolvePlayerIdentityApiPlayerResolveGet

> any resolvePlayerIdentityApiPlayerResolveGet(query)

Resolve Player Identity

Maps unstructured or messy names from Cricbuzz/Dream11 to canonical Cricsheet registry IDs.

### Example

```ts
import {
  Configuration,
  MatchesApi,
} from '@disha/api-client';
import type { ResolvePlayerIdentityApiPlayerResolveGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchesApi();

  const body = {
    // string (optional)
    query: query_example,
  } satisfies ResolvePlayerIdentityApiPlayerResolveGetRequest;

  try {
    const data = await api.resolvePlayerIdentityApiPlayerResolveGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **query** | `string` |  | [Optional] [Defaults to `&#39;S. Samson&#39;`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


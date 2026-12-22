# HealthApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**get2026ScheduleApiDatasets2026ScheduleGet**](HealthApi.md#get2026scheduleapidatasets2026scheduleget) | **GET** /api/datasets/2026-schedule | Get 2026 Schedule |
| [**getBattleMatrixApiMatchupsGet**](HealthApi.md#getbattlematrixapimatchupsget) | **GET** /api/matchups | Get Battle Matrix |
| [**getCricketdataLiveApiCricketdataLiveGet**](HealthApi.md#getcricketdataliveapicricketdataliveget) | **GET** /api/cricketdata/live | Get Cricketdata Live |
| [**getDataApiDataGet**](HealthApi.md#getdataapidataget) | **GET** /api/data | Get Data |
| [**getDataSourcesStatusApiDataSourcesStatusGet**](HealthApi.md#getdatasourcesstatusapidatasourcesstatusget) | **GET** /api/data-sources/status | Get Data Sources Status |
| [**getDuckdbStatsApiCricsheetDuckdbStatsGet**](HealthApi.md#getduckdbstatsapicricsheetduckdbstatsget) | **GET** /api/cricsheet/duckdb-stats | Get Duckdb Stats |
| [**getGrandLeagueTeamsApiTeamsGet**](HealthApi.md#getgrandleagueteamsapiteamsget) | **GET** /api/teams | Get Grand League Teams |
| [**getGrandLeagueTeamsApiTeamsPortfolioGet**](HealthApi.md#getgrandleagueteamsapiteamsportfolioget) | **GET** /api/teams/portfolio | Get Grand League Teams |
| [**getHealthApiHealthGet**](HealthApi.md#gethealthapihealthget) | **GET** /api/health | Get Health |
| [**getModelValidationEndpointApiModelValidationGet**](HealthApi.md#getmodelvalidationendpointapimodelvalidationget) | **GET** /api/model/validation | Get Model Validation Endpoint |
| [**getPlayerHistoryEndpointApiPlayersPlayerIdHistoryGet**](HealthApi.md#getplayerhistoryendpointapiplayersplayeridhistoryget) | **GET** /api/players/{player_id}/history | Get Player History Endpoint |
| [**getProvidersStatusApiProvidersStatusGet**](HealthApi.md#getprovidersstatusapiprovidersstatusget) | **GET** /api/providers/status | Get Providers Status |
| [**getSpecificMatchupApiMatchupsBatterIdBowlerIdGet**](HealthApi.md#getspecificmatchupapimatchupsbatteridbowleridget) | **GET** /api/matchups/{batter_id}/{bowler_id} | Get Specific Matchup |
| [**getTenScenariosApiOrtoolsTenScenariosGet**](HealthApi.md#gettenscenariosapiortoolstenscenariosget) | **GET** /api/ortools/ten-scenarios | Get Ten Scenarios |
| [**retiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGet**](HealthApi.md#retiredcommercialproviderapiroanuzfantasypointsmatchkeyget) | **GET** /api/roanuz/fantasy-points/{match_key} | Retired Commercial Provider |
| [**retiredCommercialProviderApiRoanuzMatchMatchKeyGet**](HealthApi.md#retiredcommercialproviderapiroanuzmatchmatchkeyget) | **GET** /api/roanuz/match/{match_key} | Retired Commercial Provider |
| [**retiredCommercialProviderApiSportmonksFixtureFixtureIdGet**](HealthApi.md#retiredcommercialproviderapisportmonksfixturefixtureidget) | **GET** /api/sportmonks/fixture/{fixture_id} | Retired Commercial Provider |
| [**retiredCommercialProviderApiSportmonksLivescoresGet**](HealthApi.md#retiredcommercialproviderapisportmonkslivescoresget) | **GET** /api/sportmonks/livescores | Retired Commercial Provider |



## get2026ScheduleApiDatasets2026ScheduleGet

> any get2026ScheduleApiDatasets2026ScheduleGet()

Get 2026 Schedule

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { Get2026ScheduleApiDatasets2026ScheduleGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.get2026ScheduleApiDatasets2026ScheduleGet();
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


## getBattleMatrixApiMatchupsGet

> any getBattleMatrixApiMatchupsGet()

Get Battle Matrix

Retired endpoint - no shipped fixture data.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetBattleMatrixApiMatchupsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getBattleMatrixApiMatchupsGet();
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


## getCricketdataLiveApiCricketdataLiveGet

> any getCricketdataLiveApiCricketdataLiveGet()

Get Cricketdata Live

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetCricketdataLiveApiCricketdataLiveGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getCricketdataLiveApiCricketdataLiveGet();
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


## getDataApiDataGet

> any getDataApiDataGet()

Get Data

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetDataApiDataGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getDataApiDataGet();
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


## getDataSourcesStatusApiDataSourcesStatusGet

> any getDataSourcesStatusApiDataSourcesStatusGet()

Get Data Sources Status

Report measured local archive and on-demand provider connectivity.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetDataSourcesStatusApiDataSourcesStatusGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getDataSourcesStatusApiDataSourcesStatusGet();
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


## getDuckdbStatsApiCricsheetDuckdbStatsGet

> any getDuckdbStatsApiCricsheetDuckdbStatsGet()

Get Duckdb Stats

Returns real-time status and row count from the DuckDB columnar ball-by-ball repository.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetDuckdbStatsApiCricsheetDuckdbStatsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getDuckdbStatsApiCricsheetDuckdbStatsGet();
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


## getGrandLeagueTeamsApiTeamsGet

> any getGrandLeagueTeamsApiTeamsGet()

Get Grand League Teams

Never return a historical fixed-opponent fantasy portfolio.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetGrandLeagueTeamsApiTeamsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getGrandLeagueTeamsApiTeamsGet();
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


## getGrandLeagueTeamsApiTeamsPortfolioGet

> any getGrandLeagueTeamsApiTeamsPortfolioGet()

Get Grand League Teams

Never return a historical fixed-opponent fantasy portfolio.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetGrandLeagueTeamsApiTeamsPortfolioGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getGrandLeagueTeamsApiTeamsPortfolioGet();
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


## getHealthApiHealthGet

> any getHealthApiHealthGet()

Get Health

Process liveness plus measured database readiness; no external health claims.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetHealthApiHealthGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getHealthApiHealthGet();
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


## getModelValidationEndpointApiModelValidationGet

> any getModelValidationEndpointApiModelValidationGet()

Get Model Validation Endpoint

Reports out-of-time chronological validation metrics across historical WT20 matches.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetModelValidationEndpointApiModelValidationGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getModelValidationEndpointApiModelValidationGet();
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


## getPlayerHistoryEndpointApiPlayersPlayerIdHistoryGet

> any getPlayerHistoryEndpointApiPlayersPlayerIdHistoryGet(playerId)

Get Player History Endpoint

Retired endpoint - no shipped fixture data.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetPlayerHistoryEndpointApiPlayersPlayerIdHistoryGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string
    playerId: playerId_example,
  } satisfies GetPlayerHistoryEndpointApiPlayersPlayerIdHistoryGetRequest;

  try {
    const data = await api.getPlayerHistoryEndpointApiPlayersPlayerIdHistoryGet(body);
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
| **playerId** | `string` |  | [Defaults to `undefined`] |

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


## getProvidersStatusApiProvidersStatusGet

> any getProvidersStatusApiProvidersStatusGet()

Get Providers Status

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetProvidersStatusApiProvidersStatusGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getProvidersStatusApiProvidersStatusGet();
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


## getSpecificMatchupApiMatchupsBatterIdBowlerIdGet

> any getSpecificMatchupApiMatchupsBatterIdBowlerIdGet(batterId, bowlerId)

Get Specific Matchup

Retired endpoint - no shipped fixture data.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetSpecificMatchupApiMatchupsBatterIdBowlerIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string
    batterId: batterId_example,
    // string
    bowlerId: bowlerId_example,
  } satisfies GetSpecificMatchupApiMatchupsBatterIdBowlerIdGetRequest;

  try {
    const data = await api.getSpecificMatchupApiMatchupsBatterIdBowlerIdGet(body);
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
| **batterId** | `string` |  | [Defaults to `undefined`] |
| **bowlerId** | `string` |  | [Defaults to `undefined`] |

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


## getTenScenariosApiOrtoolsTenScenariosGet

> any getTenScenariosApiOrtoolsTenScenariosGet()

Get Ten Scenarios

Retired endpoint - no shipped fixture data.

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { GetTenScenariosApiOrtoolsTenScenariosGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  try {
    const data = await api.getTenScenariosApiOrtoolsTenScenariosGet();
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


## retiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGet

> any retiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGet(matchKey, fixtureId)

Retired Commercial Provider

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { RetiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string
    matchKey: matchKey_example,
    // string (optional)
    fixtureId: fixtureId_example,
  } satisfies RetiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGetRequest;

  try {
    const data = await api.retiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGet(body);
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
| **matchKey** | `string` |  | [Defaults to `undefined`] |
| **fixtureId** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## retiredCommercialProviderApiRoanuzMatchMatchKeyGet

> any retiredCommercialProviderApiRoanuzMatchMatchKeyGet(matchKey, fixtureId)

Retired Commercial Provider

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { RetiredCommercialProviderApiRoanuzMatchMatchKeyGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string
    matchKey: matchKey_example,
    // string (optional)
    fixtureId: fixtureId_example,
  } satisfies RetiredCommercialProviderApiRoanuzMatchMatchKeyGetRequest;

  try {
    const data = await api.retiredCommercialProviderApiRoanuzMatchMatchKeyGet(body);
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
| **matchKey** | `string` |  | [Defaults to `undefined`] |
| **fixtureId** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## retiredCommercialProviderApiSportmonksFixtureFixtureIdGet

> any retiredCommercialProviderApiSportmonksFixtureFixtureIdGet(fixtureId, matchKey)

Retired Commercial Provider

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { RetiredCommercialProviderApiSportmonksFixtureFixtureIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string
    fixtureId: fixtureId_example,
    // string (optional)
    matchKey: matchKey_example,
  } satisfies RetiredCommercialProviderApiSportmonksFixtureFixtureIdGetRequest;

  try {
    const data = await api.retiredCommercialProviderApiSportmonksFixtureFixtureIdGet(body);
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
| **fixtureId** | `string` |  | [Defaults to `undefined`] |
| **matchKey** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## retiredCommercialProviderApiSportmonksLivescoresGet

> any retiredCommercialProviderApiSportmonksLivescoresGet(fixtureId, matchKey)

Retired Commercial Provider

### Example

```ts
import {
  Configuration,
  HealthApi,
} from '@disha/api-client';
import type { RetiredCommercialProviderApiSportmonksLivescoresGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new HealthApi();

  const body = {
    // string (optional)
    fixtureId: fixtureId_example,
    // string (optional)
    matchKey: matchKey_example,
  } satisfies RetiredCommercialProviderApiSportmonksLivescoresGetRequest;

  try {
    const data = await api.retiredCommercialProviderApiSportmonksLivescoresGet(body);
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
| **fixtureId** | `string` |  | [Optional] [Defaults to `undefined`] |
| **matchKey** | `string` |  | [Optional] [Defaults to `undefined`] |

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


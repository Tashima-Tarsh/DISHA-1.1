# OptimizationApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**exportLineupsCsvApiExportCsvGet**](OptimizationApi.md#exportlineupscsvapiexportcsvget) | **GET** /api/export/csv | Export Lineups Csv |
| [**generateGlTeamsEndpointApiGeneratePost**](OptimizationApi.md#generateglteamsendpointapigeneratepost) | **POST** /api/generate | Generate Gl Teams Endpoint |
| [**generateGlTeamsEndpointGeneratePost**](OptimizationApi.md#generateglteamsendpointgeneratepost) | **POST** /generate | Generate Gl Teams Endpoint |
| [**getBayesianShrinkageApiBayesShrinkageGet**](OptimizationApi.md#getbayesianshrinkageapibayesshrinkageget) | **GET** /api/bayes/shrinkage | Get Bayesian Shrinkage |
| [**getGlMatchOddsApiOddsMatchIdGet**](OptimizationApi.md#getglmatchoddsapioddsmatchidget) | **GET** /api/odds/{match_id} | Get Gl Match Odds |
| [**getGlMatchOddsOddsMatchIdGet**](OptimizationApi.md#getglmatchoddsoddsmatchidget) | **GET** /odds/{match_id} | Get Gl Match Odds |
| [**getGlMatchPlayersApiMatchesMatchIdPlayersGet**](OptimizationApi.md#getglmatchplayersapimatchesmatchidplayersget) | **GET** /api/matches/{match_id}/players | Get Gl Match Players |
| [**getGlMatchPlayersMatchesMatchIdPlayersGet**](OptimizationApi.md#getglmatchplayersmatchesmatchidplayersget) | **GET** /matches/{match_id}/players | Get Gl Match Players |
| [**getGlMatchVenueApiMatchesMatchIdVenueGet**](OptimizationApi.md#getglmatchvenueapimatchesmatchidvenueget) | **GET** /api/matches/{match_id}/venue | Get Gl Match Venue |
| [**getGlMatchVenueMatchesMatchIdVenueGet**](OptimizationApi.md#getglmatchvenuematchesmatchidvenueget) | **GET** /matches/{match_id}/venue | Get Gl Match Venue |
| [**getGlMatchesRootMatchesGet**](OptimizationApi.md#getglmatchesrootmatchesget) | **GET** /matches | Get Gl Matches Root |
| [**getOddsDevigApiOddsDevigGet**](OptimizationApi.md#getoddsdevigapioddsdevigget) | **GET** /api/odds/devig | Get Odds Devig |
| [**getOrtoolsLineupsApiLineupsGet**](OptimizationApi.md#getortoolslineupsapilineupsget) | **GET** /api/lineups | Get Ortools Lineups |
| [**getOrtoolsLineupsApiOrtoolsOptimizeGet**](OptimizationApi.md#getortoolslineupsapiortoolsoptimizeget) | **GET** /api/ortools/optimize | Get Ortools Lineups |
| [**getSavedGlTeamEntriesApiTeamsSavedGet**](OptimizationApi.md#getsavedglteamentriesapiteamssavedget) | **GET** /api/teams/saved | Get Saved Gl Team Entries |
| [**getSavedGlTeamEntriesTeamsSavedGet**](OptimizationApi.md#getsavedglteamentriesteamssavedget) | **GET** /teams/saved | Get Saved Gl Team Entries |
| [**getXgboostForecastApiXgboostForecastGet**](OptimizationApi.md#getxgboostforecastapixgboostforecastget) | **GET** /api/xgboost/forecast | Get Xgboost Forecast |
| [**queryAiAnalystApiAnalystQueryGet**](OptimizationApi.md#queryaianalystapianalystqueryget) | **GET** /api/analyst/query | Query Ai Analyst |
| [**saveGlTeamEntryApiTeamsSavePost**](OptimizationApi.md#saveglteamentryapiteamssavepost) | **POST** /api/teams/save | Save Gl Team Entry |
| [**saveGlTeamEntryTeamsSavePost**](OptimizationApi.md#saveglteamentryteamssavepost) | **POST** /teams/save | Save Gl Team Entry |
| [**simulateGlTeamsEndpointApiSimulatePost**](OptimizationApi.md#simulateglteamsendpointapisimulatepost) | **POST** /api/simulate | Simulate Gl Teams Endpoint |
| [**simulateGlTeamsEndpointSimulatePost**](OptimizationApi.md#simulateglteamsendpointsimulatepost) | **POST** /simulate | Simulate Gl Teams Endpoint |
| [**simulateRainOversApiRainSimulateGet**](OptimizationApi.md#simulaterainoversapirainsimulateget) | **GET** /api/rain/simulate | Simulate Rain Overs |



## exportLineupsCsvApiExportCsvGet

> any exportLineupsCsvApiExportCsvGet(format, teams, overs, creditStrategy, matchId, locked, excluded, exposure, confirmedXi)

Export Lineups Csv

Export through the same validated service contract as the interactive solver.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { ExportLineupsCsvApiExportCsvGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string (optional)
    format: format_example,
    // number (optional)
    teams: 56,
    // number (optional)
    overs: 56,
    // string (optional)
    creditStrategy: creditStrategy_example,
    // string (optional)
    matchId: matchId_example,
    // string (optional)
    locked: locked_example,
    // string (optional)
    excluded: excluded_example,
    // string (optional)
    exposure: exposure_example,
    // string (optional)
    confirmedXi: confirmedXi_example,
  } satisfies ExportLineupsCsvApiExportCsvGetRequest;

  try {
    const data = await api.exportLineupsCsvApiExportCsvGet(body);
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
| **format** | `string` |  | [Optional] [Defaults to `&#39;dream11&#39;`] |
| **teams** | `number` |  | [Optional] [Defaults to `20`] |
| **overs** | `number` |  | [Optional] [Defaults to `20`] |
| **creditStrategy** | `string` |  | [Optional] [Defaults to `&#39;79-85&#39;`] |
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |
| **locked** | `string` |  | [Optional] [Defaults to `undefined`] |
| **excluded** | `string` |  | [Optional] [Defaults to `undefined`] |
| **exposure** | `string` |  | [Optional] [Defaults to `undefined`] |
| **confirmedXi** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## generateGlTeamsEndpointApiGeneratePost

> any generateGlTeamsEndpointApiGeneratePost(requestBody)

Generate Gl Teams Endpoint

Generates unique Dream11 Grand League teams with differential C/VC and lowest crowd overlap.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GenerateGlTeamsEndpointApiGeneratePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any; }
    requestBody: Object,
  } satisfies GenerateGlTeamsEndpointApiGeneratePostRequest;

  try {
    const data = await api.generateGlTeamsEndpointApiGeneratePost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | |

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


## generateGlTeamsEndpointGeneratePost

> any generateGlTeamsEndpointGeneratePost(requestBody)

Generate Gl Teams Endpoint

Generates unique Dream11 Grand League teams with differential C/VC and lowest crowd overlap.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GenerateGlTeamsEndpointGeneratePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any; }
    requestBody: Object,
  } satisfies GenerateGlTeamsEndpointGeneratePostRequest;

  try {
    const data = await api.generateGlTeamsEndpointGeneratePost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | |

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


## getBayesianShrinkageApiBayesShrinkageGet

> any getBayesianShrinkageApiBayesShrinkageGet(balls, events, role, league)

Get Bayesian Shrinkage

Computes Hierarchical Bayesian Shrinkage rate and 90% credible intervals.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetBayesianShrinkageApiBayesShrinkageGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // number (optional)
    balls: 56,
    // number (optional)
    events: 56,
    // string (optional)
    role: role_example,
    // string (optional)
    league: league_example,
  } satisfies GetBayesianShrinkageApiBayesShrinkageGetRequest;

  try {
    const data = await api.getBayesianShrinkageApiBayesShrinkageGet(body);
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
| **balls** | `number` |  | [Optional] [Defaults to `25`] |
| **events** | `number` |  | [Optional] [Defaults to `8`] |
| **role** | `string` |  | [Optional] [Defaults to `&#39;TOP_ORDER&#39;`] |
| **league** | `string` |  | [Optional] [Defaults to `&#39;IPL&#39;`] |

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


## getGlMatchOddsApiOddsMatchIdGet

> any getGlMatchOddsApiOddsMatchIdGet(matchId)

Get Gl Match Odds

Returns real-time odds, devigged implied probabilities, and player props.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchOddsApiOddsMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchOddsApiOddsMatchIdGetRequest;

  try {
    const data = await api.getGlMatchOddsApiOddsMatchIdGet(body);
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


## getGlMatchOddsOddsMatchIdGet

> any getGlMatchOddsOddsMatchIdGet(matchId)

Get Gl Match Odds

Returns real-time odds, devigged implied probabilities, and player props.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchOddsOddsMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchOddsOddsMatchIdGetRequest;

  try {
    const data = await api.getGlMatchOddsOddsMatchIdGet(body);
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


## getGlMatchPlayersApiMatchesMatchIdPlayersGet

> any getGlMatchPlayersApiMatchesMatchIdPlayersGet(matchId)

Get Gl Match Players

Returns player pool with credits, predicted points, ownership %, and differential score.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchPlayersApiMatchesMatchIdPlayersGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchPlayersApiMatchesMatchIdPlayersGetRequest;

  try {
    const data = await api.getGlMatchPlayersApiMatchesMatchIdPlayersGet(body);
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


## getGlMatchPlayersMatchesMatchIdPlayersGet

> any getGlMatchPlayersMatchesMatchIdPlayersGet(matchId)

Get Gl Match Players

Returns player pool with credits, predicted points, ownership %, and differential score.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchPlayersMatchesMatchIdPlayersGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchPlayersMatchesMatchIdPlayersGetRequest;

  try {
    const data = await api.getGlMatchPlayersMatchesMatchIdPlayersGet(body);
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


## getGlMatchVenueApiMatchesMatchIdVenueGet

> any getGlMatchVenueApiMatchesMatchIdVenueGet(matchId)

Get Gl Match Venue

Returns venue intelligence: pitch report, average score, toss impact, and weather.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchVenueApiMatchesMatchIdVenueGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchVenueApiMatchesMatchIdVenueGetRequest;

  try {
    const data = await api.getGlMatchVenueApiMatchesMatchIdVenueGet(body);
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


## getGlMatchVenueMatchesMatchIdVenueGet

> any getGlMatchVenueMatchesMatchIdVenueGet(matchId)

Get Gl Match Venue

Returns venue intelligence: pitch report, average score, toss impact, and weather.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchVenueMatchesMatchIdVenueGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetGlMatchVenueMatchesMatchIdVenueGetRequest;

  try {
    const data = await api.getGlMatchVenueMatchesMatchIdVenueGet(body);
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


## getGlMatchesRootMatchesGet

> any getGlMatchesRootMatchesGet()

Get Gl Matches Root

Returns upcoming and live matches formatted for the GL Unique Team Engine.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetGlMatchesRootMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  try {
    const data = await api.getGlMatchesRootMatchesGet();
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


## getOddsDevigApiOddsDevigGet

> any getOddsDevigApiOddsDevigGet(decimalA, decimalB, teamA, teamB)

Get Odds Devig

Returns de-vigged market implied probabilities using Shin, Power, and Multiplicative methods.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetOddsDevigApiOddsDevigGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // number
    decimalA: 8.14,
    // number
    decimalB: 8.14,
    // string
    teamA: teamA_example,
    // string
    teamB: teamB_example,
  } satisfies GetOddsDevigApiOddsDevigGetRequest;

  try {
    const data = await api.getOddsDevigApiOddsDevigGet(body);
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
| **decimalA** | `number` |  | [Defaults to `undefined`] |
| **decimalB** | `number` |  | [Defaults to `undefined`] |
| **teamA** | `string` |  | [Defaults to `undefined`] |
| **teamB** | `string` |  | [Defaults to `undefined`] |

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


## getOrtoolsLineupsApiLineupsGet

> any getOrtoolsLineupsApiLineupsGet(teams, maxOverlap, spots, creditStrategy, minCredits, maxCredits, risk, scenario, captain, viceCaptain, matchId, format, overs, locked, excluded, exposure, confirmedXi, minDifferentials)

Get Ortools Lineups

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetOrtoolsLineupsApiLineupsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // number (optional)
    teams: 56,
    // number (optional)
    maxOverlap: 56,
    // number (optional)
    spots: 56,
    // string (optional)
    creditStrategy: creditStrategy_example,
    // number (optional)
    minCredits: 8.14,
    // number (optional)
    maxCredits: 8.14,
    // string (optional)
    risk: risk_example,
    // string (optional)
    scenario: scenario_example,
    // string (optional)
    captain: captain_example,
    // string (optional)
    viceCaptain: viceCaptain_example,
    // string (optional)
    matchId: matchId_example,
    // string (optional)
    format: format_example,
    // number (optional)
    overs: 56,
    // string (optional)
    locked: locked_example,
    // string (optional)
    excluded: excluded_example,
    // string (optional)
    exposure: exposure_example,
    // string (optional)
    confirmedXi: confirmedXi_example,
    // number (optional)
    minDifferentials: 56,
  } satisfies GetOrtoolsLineupsApiLineupsGetRequest;

  try {
    const data = await api.getOrtoolsLineupsApiLineupsGet(body);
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
| **teams** | `number` |  | [Optional] [Defaults to `5`] |
| **maxOverlap** | `number` |  | [Optional] [Defaults to `8`] |
| **spots** | `number` |  | [Optional] [Defaults to `700000`] |
| **creditStrategy** | `string` |  | [Optional] [Defaults to `&#39;79-85&#39;`] |
| **minCredits** | `number` |  | [Optional] [Defaults to `undefined`] |
| **maxCredits** | `number` |  | [Optional] [Defaults to `undefined`] |
| **risk** | `string` |  | [Optional] [Defaults to `&#39;HIGH_CEILING&#39;`] |
| **scenario** | `string` |  | [Optional] [Defaults to `undefined`] |
| **captain** | `string` |  | [Optional] [Defaults to `&#39;AUTO&#39;`] |
| **viceCaptain** | `string` |  | [Optional] [Defaults to `&#39;AUTO&#39;`] |
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |
| **format** | `string` |  | [Optional] [Defaults to `undefined`] |
| **overs** | `number` |  | [Optional] [Defaults to `20`] |
| **locked** | `string` |  | [Optional] [Defaults to `undefined`] |
| **excluded** | `string` |  | [Optional] [Defaults to `undefined`] |
| **exposure** | `string` |  | [Optional] [Defaults to `undefined`] |
| **confirmedXi** | `string` |  | [Optional] [Defaults to `undefined`] |
| **minDifferentials** | `number` |  | [Optional] [Defaults to `undefined`] |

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


## getOrtoolsLineupsApiOrtoolsOptimizeGet

> any getOrtoolsLineupsApiOrtoolsOptimizeGet(teams, maxOverlap, spots, creditStrategy, minCredits, maxCredits, risk, scenario, captain, viceCaptain, matchId, format, overs, locked, excluded, exposure, confirmedXi, minDifferentials)

Get Ortools Lineups

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetOrtoolsLineupsApiOrtoolsOptimizeGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // number (optional)
    teams: 56,
    // number (optional)
    maxOverlap: 56,
    // number (optional)
    spots: 56,
    // string (optional)
    creditStrategy: creditStrategy_example,
    // number (optional)
    minCredits: 8.14,
    // number (optional)
    maxCredits: 8.14,
    // string (optional)
    risk: risk_example,
    // string (optional)
    scenario: scenario_example,
    // string (optional)
    captain: captain_example,
    // string (optional)
    viceCaptain: viceCaptain_example,
    // string (optional)
    matchId: matchId_example,
    // string (optional)
    format: format_example,
    // number (optional)
    overs: 56,
    // string (optional)
    locked: locked_example,
    // string (optional)
    excluded: excluded_example,
    // string (optional)
    exposure: exposure_example,
    // string (optional)
    confirmedXi: confirmedXi_example,
    // number (optional)
    minDifferentials: 56,
  } satisfies GetOrtoolsLineupsApiOrtoolsOptimizeGetRequest;

  try {
    const data = await api.getOrtoolsLineupsApiOrtoolsOptimizeGet(body);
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
| **teams** | `number` |  | [Optional] [Defaults to `5`] |
| **maxOverlap** | `number` |  | [Optional] [Defaults to `8`] |
| **spots** | `number` |  | [Optional] [Defaults to `700000`] |
| **creditStrategy** | `string` |  | [Optional] [Defaults to `&#39;79-85&#39;`] |
| **minCredits** | `number` |  | [Optional] [Defaults to `undefined`] |
| **maxCredits** | `number` |  | [Optional] [Defaults to `undefined`] |
| **risk** | `string` |  | [Optional] [Defaults to `&#39;HIGH_CEILING&#39;`] |
| **scenario** | `string` |  | [Optional] [Defaults to `undefined`] |
| **captain** | `string` |  | [Optional] [Defaults to `&#39;AUTO&#39;`] |
| **viceCaptain** | `string` |  | [Optional] [Defaults to `&#39;AUTO&#39;`] |
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |
| **format** | `string` |  | [Optional] [Defaults to `undefined`] |
| **overs** | `number` |  | [Optional] [Defaults to `20`] |
| **locked** | `string` |  | [Optional] [Defaults to `undefined`] |
| **excluded** | `string` |  | [Optional] [Defaults to `undefined`] |
| **exposure** | `string` |  | [Optional] [Defaults to `undefined`] |
| **confirmedXi** | `string` |  | [Optional] [Defaults to `undefined`] |
| **minDifferentials** | `number` |  | [Optional] [Defaults to `undefined`] |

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


## getSavedGlTeamEntriesApiTeamsSavedGet

> any getSavedGlTeamEntriesApiTeamsSavedGet(authorization)

Get Saved Gl Team Entries

Retrieves all saved unique team entries.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetSavedGlTeamEntriesApiTeamsSavedGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string (optional)
    authorization: authorization_example,
  } satisfies GetSavedGlTeamEntriesApiTeamsSavedGetRequest;

  try {
    const data = await api.getSavedGlTeamEntriesApiTeamsSavedGet(body);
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


## getSavedGlTeamEntriesTeamsSavedGet

> any getSavedGlTeamEntriesTeamsSavedGet(authorization)

Get Saved Gl Team Entries

Retrieves all saved unique team entries.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetSavedGlTeamEntriesTeamsSavedGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string (optional)
    authorization: authorization_example,
  } satisfies GetSavedGlTeamEntriesTeamsSavedGetRequest;

  try {
    const data = await api.getSavedGlTeamEntriesTeamsSavedGet(body);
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


## getXgboostForecastApiXgboostForecastGet

> any getXgboostForecastApiXgboostForecastGet(matchId)

Get Xgboost Forecast

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { GetXgboostForecastApiXgboostForecastGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetXgboostForecastApiXgboostForecastGetRequest;

  try {
    const data = await api.getXgboostForecastApiXgboostForecastGet(body);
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


## queryAiAnalystApiAnalystQueryGet

> any queryAiAnalystApiAnalystQueryGet(q, matchId)

Query Ai Analyst

Grounded cricket intelligence query engine querying t20.duckdb and XGBoost models.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { QueryAiAnalystApiAnalystQueryGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string | Tactical query for the cricket intelligence engine
    q: q_example,
    // string
    matchId: matchId_example,
  } satisfies QueryAiAnalystApiAnalystQueryGetRequest;

  try {
    const data = await api.queryAiAnalystApiAnalystQueryGet(body);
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
| **q** | `string` | Tactical query for the cricket intelligence engine | [Defaults to `undefined`] |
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


## saveGlTeamEntryApiTeamsSavePost

> any saveGlTeamEntryApiTeamsSavePost(requestBody, authorization)

Save Gl Team Entry

Saves a generated unique team entry to persistence.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { SaveGlTeamEntryApiTeamsSavePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any | null; }
    requestBody: Object,
    // string (optional)
    authorization: authorization_example,
  } satisfies SaveGlTeamEntryApiTeamsSavePostRequest;

  try {
    const data = await api.saveGlTeamEntryApiTeamsSavePost(body);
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


## saveGlTeamEntryTeamsSavePost

> any saveGlTeamEntryTeamsSavePost(requestBody, authorization)

Save Gl Team Entry

Saves a generated unique team entry to persistence.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { SaveGlTeamEntryTeamsSavePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any; }
    requestBody: Object,
    // string (optional)
    authorization: authorization_example,
  } satisfies SaveGlTeamEntryTeamsSavePostRequest;

  try {
    const data = await api.saveGlTeamEntryTeamsSavePost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | |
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


## simulateGlTeamsEndpointApiSimulatePost

> any simulateGlTeamsEndpointApiSimulatePost(requestBody)

Simulate Gl Teams Endpoint

Simulate only legal caller XIs under bounded, explicitly uncalibrated scenarios.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { SimulateGlTeamsEndpointApiSimulatePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any; }
    requestBody: Object,
  } satisfies SimulateGlTeamsEndpointApiSimulatePostRequest;

  try {
    const data = await api.simulateGlTeamsEndpointApiSimulatePost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | |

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


## simulateGlTeamsEndpointSimulatePost

> any simulateGlTeamsEndpointSimulatePost(requestBody)

Simulate Gl Teams Endpoint

Simulate only legal caller XIs under bounded, explicitly uncalibrated scenarios.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { SimulateGlTeamsEndpointSimulatePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // { [key: string]: any; }
    requestBody: Object,
  } satisfies SimulateGlTeamsEndpointSimulatePostRequest;

  try {
    const data = await api.simulateGlTeamsEndpointSimulatePost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | |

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


## simulateRainOversApiRainSimulateGet

> any simulateRainOversApiRainSimulateGet(matchId, overs)

Simulate Rain Overs

Simulates rain-interrupted match conditions, DLS targets, bowler quotas, and player impacts.

### Example

```ts
import {
  Configuration,
  OptimizationApi,
} from '@disha/api-client';
import type { SimulateRainOversApiRainSimulateGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OptimizationApi();

  const body = {
    // string
    matchId: matchId_example,
    // number (optional)
    overs: 56,
  } satisfies SimulateRainOversApiRainSimulateGetRequest;

  try {
    const data = await api.simulateRainOversApiRainSimulateGet(body);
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
| **overs** | `number` |  | [Optional] [Defaults to `12`] |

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


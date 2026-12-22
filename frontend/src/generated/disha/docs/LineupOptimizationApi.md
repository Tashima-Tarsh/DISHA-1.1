# LineupOptimizationApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**getSavedTeamApiV1LineupTeamsSavedTeamIdGet**](LineupOptimizationApi.md#getsavedteamapiv1lineupteamssavedteamidget) | **GET** /api/v1/lineup/teams/saved/{team_id} | Get Saved Team |
| [**listSavedTeamsApiV1LineupTeamsSavedGet**](LineupOptimizationApi.md#listsavedteamsapiv1lineupteamssavedget) | **GET** /api/v1/lineup/teams/saved | List Saved Teams |
| [**oneBestGlTeamApiV1LineupOneBestGlPost**](LineupOptimizationApi.md#onebestglteamapiv1lineuponebestglpost) | **POST** /api/v1/lineup/one-best-gl | One Best Gl Team |
| [**optimizeLineupApiV1LineupOptimizePost**](LineupOptimizationApi.md#optimizelineupapiv1lineupoptimizepost) | **POST** /api/v1/lineup/optimize | Optimize Lineup |
| [**saveTeamApiV1LineupTeamsSavePost**](LineupOptimizationApi.md#saveteamapiv1lineupteamssavepost) | **POST** /api/v1/lineup/teams/save | Save Team |



## getSavedTeamApiV1LineupTeamsSavedTeamIdGet

> any getSavedTeamApiV1LineupTeamsSavedTeamIdGet(teamId, matchId, authorization)

Get Saved Team

### Example

```ts
import {
  Configuration,
  LineupOptimizationApi,
} from '@disha/api-client';
import type { GetSavedTeamApiV1LineupTeamsSavedTeamIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new LineupOptimizationApi();

  const body = {
    // string
    teamId: teamId_example,
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies GetSavedTeamApiV1LineupTeamsSavedTeamIdGetRequest;

  try {
    const data = await api.getSavedTeamApiV1LineupTeamsSavedTeamIdGet(body);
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
| **teamId** | `string` |  | [Defaults to `undefined`] |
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


## listSavedTeamsApiV1LineupTeamsSavedGet

> any listSavedTeamsApiV1LineupTeamsSavedGet(matchId, authorization)

List Saved Teams

List saved teams for the authenticated user, optionally scoped to a match.

### Example

```ts
import {
  Configuration,
  LineupOptimizationApi,
} from '@disha/api-client';
import type { ListSavedTeamsApiV1LineupTeamsSavedGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new LineupOptimizationApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies ListSavedTeamsApiV1LineupTeamsSavedGetRequest;

  try {
    const data = await api.listSavedTeamsApiV1LineupTeamsSavedGet(body);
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


## oneBestGlTeamApiV1LineupOneBestGlPost

> any oneBestGlTeamApiV1LineupOneBestGlPost(glEngineTeamsOptimizeRequest, authorization)

One Best Gl Team

ONE BEST GL TEAM mode: a single high-upside, differentiated lineup.  Returns one lineup with full rationale, correlation explanation, risks and data provenance. Makes no Rank 1 guarantee.

### Example

```ts
import {
  Configuration,
  LineupOptimizationApi,
} from '@disha/api-client';
import type { OneBestGlTeamApiV1LineupOneBestGlPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new LineupOptimizationApi();

  const body = {
    // GlEngineTeamsOptimizeRequest
    glEngineTeamsOptimizeRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies OneBestGlTeamApiV1LineupOneBestGlPostRequest;

  try {
    const data = await api.oneBestGlTeamApiV1LineupOneBestGlPost(body);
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
| **glEngineTeamsOptimizeRequest** | [GlEngineTeamsOptimizeRequest](GlEngineTeamsOptimizeRequest.md) |  | |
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


## optimizeLineupApiV1LineupOptimizePost

> any optimizeLineupApiV1LineupOptimizePost(glEngineTeamsOptimizeRequest, authorization)

Optimize Lineup

Generate constraint-valid Grand League or Small League lineups.  Delegates to the OR-Tools CP-SAT solver. Ownership/credit values come from the registered match pool; missing ownership is treated as unavailable, never fabricated.

### Example

```ts
import {
  Configuration,
  LineupOptimizationApi,
} from '@disha/api-client';
import type { OptimizeLineupApiV1LineupOptimizePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new LineupOptimizationApi();

  const body = {
    // GlEngineTeamsOptimizeRequest
    glEngineTeamsOptimizeRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies OptimizeLineupApiV1LineupOptimizePostRequest;

  try {
    const data = await api.optimizeLineupApiV1LineupOptimizePost(body);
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
| **glEngineTeamsOptimizeRequest** | [GlEngineTeamsOptimizeRequest](GlEngineTeamsOptimizeRequest.md) |  | |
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


## saveTeamApiV1LineupTeamsSavePost

> any saveTeamApiV1LineupTeamsSavePost(saveTeamRequest, authorization)

Save Team

Persist a generated team to DynamoDB, isolated by Cognito user and match.

### Example

```ts
import {
  Configuration,
  LineupOptimizationApi,
} from '@disha/api-client';
import type { SaveTeamApiV1LineupTeamsSavePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new LineupOptimizationApi();

  const body = {
    // SaveTeamRequest
    saveTeamRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies SaveTeamApiV1LineupTeamsSavePostRequest;

  try {
    const data = await api.saveTeamApiV1LineupTeamsSavePost(body);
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
| **saveTeamRequest** | [SaveTeamRequest](SaveTeamRequest.md) |  | |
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


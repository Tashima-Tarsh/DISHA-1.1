# MatchWorkflowApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**confirmXiApiV1MatchXiConfirmPost**](MatchWorkflowApi.md#confirmxiapiv1matchxiconfirmpost) | **POST** /api/v1/match/xi/confirm | Confirm Xi |
| [**getLifecycleApiV1MatchLifecycleMatchIdGet**](MatchWorkflowApi.md#getlifecycleapiv1matchlifecyclematchidget) | **GET** /api/v1/match/lifecycle/{match_id} | Get Lifecycle |
| [**glOptimizeApiV1MatchGlOptimizeMatchIdPost**](MatchWorkflowApi.md#gloptimizeapiv1matchgloptimizematchidpost) | **POST** /api/v1/match/gl/optimize/{match_id} | Gl Optimize |
| [**playerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGet**](MatchWorkflowApi.md#playerintelligenceapiv1matchplayerintelligencematchidplayeridget) | **GET** /api/v1/match/player-intelligence/{match_id}/{player_id} | Player Intelligence |
| [**postTossRecalculationApiV1MatchPostTossRecalcMatchIdPost**](MatchWorkflowApi.md#posttossrecalculationapiv1matchposttossrecalcmatchidpost) | **POST** /api/v1/match/post-toss-recalc/{match_id} | Post Toss Recalculation |
| [**preMatchResearchApiV1MatchPreMatchResearchMatchIdGet**](MatchWorkflowApi.md#prematchresearchapiv1matchprematchresearchmatchidget) | **GET** /api/v1/match/pre-match-research/{match_id} | Pre Match Research |
| [**recordTossApiV1MatchTossPost**](MatchWorkflowApi.md#recordtossapiv1matchtosspost) | **POST** /api/v1/match/toss | Record Toss |
| [**registerMatchApiV1MatchRegisterPost**](MatchWorkflowApi.md#registermatchapiv1matchregisterpost) | **POST** /api/v1/match/register | Register Match |
| [**registerMatchupDataApiV1MatchMatchupDataPost**](MatchWorkflowApi.md#registermatchupdataapiv1matchmatchupdatapost) | **POST** /api/v1/match/matchup-data | Register Matchup Data |
| [**registerPlayerPoolApiV1MatchPlayerPoolPost**](MatchWorkflowApi.md#registerplayerpoolapiv1matchplayerpoolpost) | **POST** /api/v1/match/player-pool | Register Player Pool |



## confirmXiApiV1MatchXiConfirmPost

> any confirmXiApiV1MatchXiConfirmPost(xIConfirmRequest, authorization)

Confirm Xi

Confirm the 22-player starting XI and lock unconfirmed players out of eligibility.  Requires exactly 11 players per team drawn from the registered pool.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { ConfirmXiApiV1MatchXiConfirmPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // XIConfirmRequest
    xIConfirmRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies ConfirmXiApiV1MatchXiConfirmPostRequest;

  try {
    const data = await api.confirmXiApiV1MatchXiConfirmPost(body);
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
| **xIConfirmRequest** | [XIConfirmRequest](XIConfirmRequest.md) |  | |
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


## getLifecycleApiV1MatchLifecycleMatchIdGet

> any getLifecycleApiV1MatchLifecycleMatchIdGet(matchId, authorization)

Get Lifecycle

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { GetLifecycleApiV1MatchLifecycleMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies GetLifecycleApiV1MatchLifecycleMatchIdGetRequest;

  try {
    const data = await api.getLifecycleApiV1MatchLifecycleMatchIdGet(body);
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


## glOptimizeApiV1MatchGlOptimizeMatchIdPost

> any glOptimizeApiV1MatchGlOptimizeMatchIdPost(matchId, gLOptimizeRequest, authorization)

Gl Optimize

Generate one best GL team using matchup intelligence and CP-SAT optimization.  Requires confirmed XI. Uses batter-vs-bowler H2H advantage as an additive objective term alongside projected points. No ownership percentages are fabricated; only supplied values are used.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { GlOptimizeApiV1MatchGlOptimizeMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // string
    matchId: matchId_example,
    // GLOptimizeRequest
    gLOptimizeRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies GlOptimizeApiV1MatchGlOptimizeMatchIdPostRequest;

  try {
    const data = await api.glOptimizeApiV1MatchGlOptimizeMatchIdPost(body);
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
| **gLOptimizeRequest** | [GLOptimizeRequest](GLOptimizeRequest.md) |  | |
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


## playerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGet

> any playerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGet(matchId, playerId, authorization)

Player Intelligence

Retrieve computed historical evidence for a player within a match context.  Separates observed facts (from DuckDB archive) from model estimates. Missing evidence is reported as unavailable; nothing is fabricated.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { PlayerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // string
    matchId: matchId_example,
    // string
    playerId: playerId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies PlayerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGetRequest;

  try {
    const data = await api.playerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGet(body);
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
| **playerId** | `string` |  | [Defaults to `undefined`] |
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


## postTossRecalculationApiV1MatchPostTossRecalcMatchIdPost

> PostTossRecalcResponse postTossRecalculationApiV1MatchPostTossRecalcMatchIdPost(matchId, authorization)

Post Toss Recalculation

Recalculate match intelligence after toss and confirmed XI.  Removes unconfirmed players, recalculates batting positions, bowling opportunities, and individual matchups based on the confirmed 22-player pool.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { PostTossRecalculationApiV1MatchPostTossRecalcMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies PostTossRecalculationApiV1MatchPostTossRecalcMatchIdPostRequest;

  try {
    const data = await api.postTossRecalculationApiV1MatchPostTossRecalcMatchIdPost(body);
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

[**PostTossRecalcResponse**](PostTossRecalcResponse.md)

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


## preMatchResearchApiV1MatchPreMatchResearchMatchIdGet

> PreMatchResearchResponse preMatchResearchApiV1MatchPreMatchResearchMatchIdGet(matchId, authorization)

Pre Match Research

Generate pre-match research intelligence before the toss.  Uses registered player pool and any supplied H2H matchup data. Does NOT require confirmed XI or toss. Marked as pre-toss estimates.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { PreMatchResearchApiV1MatchPreMatchResearchMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies PreMatchResearchApiV1MatchPreMatchResearchMatchIdGetRequest;

  try {
    const data = await api.preMatchResearchApiV1MatchPreMatchResearchMatchIdGet(body);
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

[**PreMatchResearchResponse**](PreMatchResearchResponse.md)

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


## recordTossApiV1MatchTossPost

> any recordTossApiV1MatchTossPost(tossRecordRequest, authorization)

Record Toss

Record the attested toss winner and decision for a connected fixture.  User-attested evidence; marked as such, not provider-verified.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { RecordTossApiV1MatchTossPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // TossRecordRequest
    tossRecordRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies RecordTossApiV1MatchTossPostRequest;

  try {
    const data = await api.recordTossApiV1MatchTossPost(body);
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
| **tossRecordRequest** | [TossRecordRequest](TossRecordRequest.md) |  | |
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


## registerMatchApiV1MatchRegisterPost

> any registerMatchApiV1MatchRegisterPost(matchRegisterRequest, authorization)

Register Match

Register a new fixture and initialise its lifecycle at DISCOVERED.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { RegisterMatchApiV1MatchRegisterPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // MatchRegisterRequest
    matchRegisterRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies RegisterMatchApiV1MatchRegisterPostRequest;

  try {
    const data = await api.registerMatchApiV1MatchRegisterPost(body);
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
| **matchRegisterRequest** | [MatchRegisterRequest](MatchRegisterRequest.md) |  | |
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


## registerMatchupDataApiV1MatchMatchupDataPost

> any registerMatchupDataApiV1MatchMatchupDataPost(matchupDataRequest, authorization)

Register Matchup Data

Register operator-supplied head-to-head batter-vs-bowler battle records.  These feed the matchup intelligence engine and GL optimizer. No data is fabricated; only supplied records are stored.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { RegisterMatchupDataApiV1MatchMatchupDataPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // MatchupDataRequest
    matchupDataRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies RegisterMatchupDataApiV1MatchMatchupDataPostRequest;

  try {
    const data = await api.registerMatchupDataApiV1MatchMatchupDataPost(body);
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
| **matchupDataRequest** | [MatchupDataRequest](MatchupDataRequest.md) |  | |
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


## registerPlayerPoolApiV1MatchPlayerPoolPost

> any registerPlayerPoolApiV1MatchPlayerPoolPost(playerPoolRequest, authorization)

Register Player Pool

Register the actual player pool for a match with credits and roles.  Never invents player IDs, credits or ownership values. Ownership percentages must be supplied by the operator or left unavailable.

### Example

```ts
import {
  Configuration,
  MatchWorkflowApi,
} from '@disha/api-client';
import type { RegisterPlayerPoolApiV1MatchPlayerPoolPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new MatchWorkflowApi();

  const body = {
    // PlayerPoolRequest
    playerPoolRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies RegisterPlayerPoolApiV1MatchPlayerPoolPostRequest;

  try {
    const data = await api.registerPlayerPoolApiV1MatchPlayerPoolPost(body);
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
| **playerPoolRequest** | [PlayerPoolRequest](PlayerPoolRequest.md) |  | |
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


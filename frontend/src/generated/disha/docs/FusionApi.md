# FusionApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**getDataFusionStatusApiFusionStatusGet**](FusionApi.md#getdatafusionstatusapifusionstatusget) | **GET** /api/fusion/status | Get Data Fusion Status |
| [**getH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGet**](FusionApi.md#geth2hmatchupdetailapifusionmatchupsbatteridbowleridget) | **GET** /api/fusion/matchups/{batter_id}/{bowler_id} | Get H2H Matchup Detail |
| [**getLiveTriggerStatusApiTriggerStatusMatchIdGet**](FusionApi.md#getlivetriggerstatusapitriggerstatusmatchidget) | **GET** /api/trigger/status/{match_id} | Get Live Trigger Status |
| [**runDataFusionPipelineEndpointApiFusionRunPipelinePost**](FusionApi.md#rundatafusionpipelineendpointapifusionrunpipelinepost) | **POST** /api/fusion/run-pipeline | Run Data Fusion Pipeline Endpoint |
| [**triggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPost**](FusionApi.md#triggeradvancecutoffapitriggeradvancecutoffmatchidpost) | **POST** /api/trigger/advance-cutoff/{match_id} | Trigger Advance Cutoff |
| [**triggerSimulateLineupApiTriggerSimulateLineupMatchIdPost**](FusionApi.md#triggersimulatelineupapitriggersimulatelineupmatchidpost) | **POST** /api/trigger/simulate-lineup/{match_id} | Trigger Simulate Lineup |
| [**triggerSimulateTossApiTriggerSimulateTossMatchIdPost**](FusionApi.md#triggersimulatetossapitriggersimulatetossmatchidpost) | **POST** /api/trigger/simulate-toss/{match_id} | Trigger Simulate Toss |



## getDataFusionStatusApiFusionStatusGet

> any getDataFusionStatusApiFusionStatusGet()

Get Data Fusion Status

Returns data fusion pipeline status, repository freshness, and parquet row counts.

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { GetDataFusionStatusApiFusionStatusGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  try {
    const data = await api.getDataFusionStatusApiFusionStatusGet();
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


## getH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGet

> any getH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGet(batterId, bowlerId)

Get H2H Matchup Detail

Retrieves specific batter vs bowler matchup row with Pitchnama tilt meter.

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { GetH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string
    batterId: batterId_example,
    // string
    bowlerId: bowlerId_example,
  } satisfies GetH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGetRequest;

  try {
    const data = await api.getH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGet(body);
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


## getLiveTriggerStatusApiTriggerStatusMatchIdGet

> any getLiveTriggerStatusApiTriggerStatusMatchIdGet(matchId)

Get Live Trigger Status

Retrieves the current state machine status (SCHEDULED, TOSS_PENDING, TOSS_DONE, LINEUP_LOCKED, LIVE).

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { GetLiveTriggerStatusApiTriggerStatusMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetLiveTriggerStatusApiTriggerStatusMatchIdGetRequest;

  try {
    const data = await api.getLiveTriggerStatusApiTriggerStatusMatchIdGet(body);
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


## runDataFusionPipelineEndpointApiFusionRunPipelinePost

> any runDataFusionPipelineEndpointApiFusionRunPipelinePost(authorization)

Run Data Fusion Pipeline Endpoint

Manually triggers the full data fusion ingestion and feature engineering pipeline.

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { RunDataFusionPipelineEndpointApiFusionRunPipelinePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string (optional)
    authorization: authorization_example,
  } satisfies RunDataFusionPipelineEndpointApiFusionRunPipelinePostRequest;

  try {
    const data = await api.runDataFusionPipelineEndpointApiFusionRunPipelinePost(body);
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


## triggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPost

> any triggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPost(matchId, authorization)

Trigger Advance Cutoff

Advances match to T-5 min final cutoff (LIVE_SOON -&gt; LIVE).

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { TriggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies TriggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPostRequest;

  try {
    const data = await api.triggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPost(body);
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


## triggerSimulateLineupApiTriggerSimulateLineupMatchIdPost

> any triggerSimulateLineupApiTriggerSimulateLineupMatchIdPost(matchId, authorization, requestBody)

Trigger Simulate Lineup

Simulates confirmed 22-player lineup, locks roster, regenerates unique teams, and updates artifacts.

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { TriggerSimulateLineupApiTriggerSimulateLineupMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
    // { [key: string]: any; } (optional)
    requestBody: Object,
  } satisfies TriggerSimulateLineupApiTriggerSimulateLineupMatchIdPostRequest;

  try {
    const data = await api.triggerSimulateLineupApiTriggerSimulateLineupMatchIdPost(body);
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
| **requestBody** | `{ [key: string]: any; }` |  | [Optional] |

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


## triggerSimulateTossApiTriggerSimulateTossMatchIdPost

> any triggerSimulateTossApiTriggerSimulateTossMatchIdPost(matchId, requestBody, authorization)

Trigger Simulate Toss

Simulates live toss detection, sets TOSS_DONE, and applies tactical score adjustments.

### Example

```ts
import {
  Configuration,
  FusionApi,
} from '@disha/api-client';
import type { TriggerSimulateTossApiTriggerSimulateTossMatchIdPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new FusionApi();

  const body = {
    // string
    matchId: matchId_example,
    // { [key: string]: any; }
    requestBody: Object,
    // string (optional)
    authorization: authorization_example,
  } satisfies TriggerSimulateTossApiTriggerSimulateTossMatchIdPostRequest;

  try {
    const data = await api.triggerSimulateTossApiTriggerSimulateTossMatchIdPost(body);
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


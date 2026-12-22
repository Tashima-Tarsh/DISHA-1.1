# ResearchIntelligenceApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**analyzeApiIntelligenceAnalyzePost**](ResearchIntelligenceApi.md#analyzeapiintelligenceanalyzepost) | **POST** /api/intelligence/analyze | Analyze |
| [**getReportApiIntelligenceReportMatchIdGet**](ResearchIntelligenceApi.md#getreportapiintelligencereportmatchidget) | **GET** /api/intelligence/report/{match_id} | Get Report |
| [**intelligenceStatusApiIntelligenceStatusGet**](ResearchIntelligenceApi.md#intelligencestatusapiintelligencestatusget) | **GET** /api/intelligence/status | Intelligence Status |
| [**listIntelligenceModelsApiIntelligenceModelsGet**](ResearchIntelligenceApi.md#listintelligencemodelsapiintelligencemodelsget) | **GET** /api/intelligence/models | List Intelligence Models |



## analyzeApiIntelligenceAnalyzePost

> any analyzeApiIntelligenceAnalyzePost(fixture, simulations, seed, authorization)

Analyze

### Example

```ts
import {
  Configuration,
  ResearchIntelligenceApi,
} from '@disha/api-client';
import type { AnalyzeApiIntelligenceAnalyzePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new ResearchIntelligenceApi();

  const body = {
    // Fixture
    fixture: ...,
    // number (optional)
    simulations: 56,
    // number (optional)
    seed: 56,
    // string (optional)
    authorization: authorization_example,
  } satisfies AnalyzeApiIntelligenceAnalyzePostRequest;

  try {
    const data = await api.analyzeApiIntelligenceAnalyzePost(body);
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
| **fixture** | [Fixture](Fixture.md) |  | |
| **simulations** | `number` |  | [Optional] [Defaults to `100`] |
| **seed** | `number` |  | [Optional] [Defaults to `42`] |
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


## getReportApiIntelligenceReportMatchIdGet

> any getReportApiIntelligenceReportMatchIdGet(matchId)

Get Report

### Example

```ts
import {
  Configuration,
  ResearchIntelligenceApi,
} from '@disha/api-client';
import type { GetReportApiIntelligenceReportMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new ResearchIntelligenceApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetReportApiIntelligenceReportMatchIdGetRequest;

  try {
    const data = await api.getReportApiIntelligenceReportMatchIdGet(body);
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


## intelligenceStatusApiIntelligenceStatusGet

> any intelligenceStatusApiIntelligenceStatusGet()

Intelligence Status

### Example

```ts
import {
  Configuration,
  ResearchIntelligenceApi,
} from '@disha/api-client';
import type { IntelligenceStatusApiIntelligenceStatusGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new ResearchIntelligenceApi();

  try {
    const data = await api.intelligenceStatusApiIntelligenceStatusGet();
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


## listIntelligenceModelsApiIntelligenceModelsGet

> any listIntelligenceModelsApiIntelligenceModelsGet()

List Intelligence Models

### Example

```ts
import {
  Configuration,
  ResearchIntelligenceApi,
} from '@disha/api-client';
import type { ListIntelligenceModelsApiIntelligenceModelsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new ResearchIntelligenceApi();

  try {
    const data = await api.listIntelligenceModelsApiIntelligenceModelsGet();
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



# PreMatchResearchResponse


## Properties

Name | Type
------------ | -------------
`matchId` | string
`lifecycleState` | string
`homeTeam` | string
`awayTeam` | string
`format` | string
`venue` | string
`tossRecorded` | boolean
`xiConfirmed` | boolean
`playerPoolSize` | number
`matchupRecordsAvailable` | number
`matchupIntelligence` | { [key: string]: any; }
`playerIntelligence` | Array&lt;{ [key: string]: any; }&gt;
`dataProvenance` | { [key: string]: any; }
`researchTimestamp` | string

## Example

```typescript
import type { PreMatchResearchResponse } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "lifecycleState": null,
  "homeTeam": null,
  "awayTeam": null,
  "format": null,
  "venue": null,
  "tossRecorded": null,
  "xiConfirmed": null,
  "playerPoolSize": null,
  "matchupRecordsAvailable": null,
  "matchupIntelligence": null,
  "playerIntelligence": null,
  "dataProvenance": null,
  "researchTimestamp": null,
} satisfies PreMatchResearchResponse

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PreMatchResearchResponse
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)



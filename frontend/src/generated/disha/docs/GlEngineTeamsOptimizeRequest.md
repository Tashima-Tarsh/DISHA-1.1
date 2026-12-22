
# GlEngineTeamsOptimizeRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`mode` | string
`teams` | number
`maxOverlap` | number
`creditStrategy` | string
`minCredits` | number
`maxCredits` | number
`risk` | string
`scenario` | string
`captain` | string
`viceCaptain` | string
`overs` | number
`locked` | string
`excluded` | string
`exposure` | string
`confirmedXi` | string
`minDifferentials` | number
`spots` | number

## Example

```typescript
import type { GlEngineTeamsOptimizeRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "mode": null,
  "teams": null,
  "maxOverlap": null,
  "creditStrategy": null,
  "minCredits": null,
  "maxCredits": null,
  "risk": null,
  "scenario": null,
  "captain": null,
  "viceCaptain": null,
  "overs": null,
  "locked": null,
  "excluded": null,
  "exposure": null,
  "confirmedXi": null,
  "minDifferentials": null,
  "spots": null,
} satisfies GlEngineTeamsOptimizeRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as GlEngineTeamsOptimizeRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)



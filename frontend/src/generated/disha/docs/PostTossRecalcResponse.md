
# PostTossRecalcResponse


## Properties

Name | Type
------------ | -------------
`matchId` | string
`tossWinner` | string
`tossDecision` | string
`xiConfirmed` | boolean
`recalculatedAt` | string
`matchupIntelligence` | { [key: string]: any; }
`playerIntelligence` | Array&lt;{ [key: string]: any; }&gt;
`dataProvenance` | { [key: string]: any; }

## Example

```typescript
import type { PostTossRecalcResponse } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "tossWinner": null,
  "tossDecision": null,
  "xiConfirmed": null,
  "recalculatedAt": null,
  "matchupIntelligence": null,
  "playerIntelligence": null,
  "dataProvenance": null,
} satisfies PostTossRecalcResponse

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PostTossRecalcResponse
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


